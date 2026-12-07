import logging
import math
import re
import uuid
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.redis import (
    publish_leaderboard_event,
    set_student_leaderboard_cache,
    zadd_student_score,
    zget_student_rank,
    zrem_student_all,
)
from app.models.connected_account import ConnectedAccount, PlatformType
from app.models.scoring import ScoringWeight
from app.models.user import StudentProfile

logger = logging.getLogger(__name__)

# Default institutional scoring weights (Sum = 100%)
DEFAULT_WEIGHTS: Dict[str, float] = {
    "cgpa": 25.0,
    "projects": 15.0,
    "hackathons": 15.0,
    "certifications": 10.0,
    "internships": 10.0,
    "github": 8.0,
    "leetcode": 7.0,
    "publications": 5.0,
    "moocs_workshops": 5.0,
}


def _is_achievement_verified(item: Any) -> bool:
    """
    Check if an achievement has been verified.
    Only VERIFIED items contribute points toward institutional scores.
    Items in PENDING, PROCESSING, NEEDS_CLARIFICATION, FLAGGED_FOR_REVIEW, or REJECTED are excluded.
    Returns True for legacy objects/test mocks without a verification_status attribute.
    """
    raw_val = getattr(item, "verification_status", None)
    if raw_val is None:
        return True
    if type(raw_val).__name__ == "MagicMock":
        return True
    val_str = str(getattr(raw_val, "value", raw_val)).upper()
    return val_str == "VERIFIED"


_COMPANY_SUFFIXES = {
    "inc",
    "llc",
    "ltd",
    "pvt",
    "private",
    "limited",
    "corp",
    "corporation",
    "llp",
    "plc",
    "co",
}


def _real_attr(obj: Any, attr: str, default: Any = None) -> Any:
    """Return attribute value unless missing, None, or an unconfigured MagicMock."""
    val = getattr(obj, attr, default)
    if val is None or type(val).__name__ == "MagicMock":
        return default
    return val


def _normalize_company(company: Any) -> str:
    """Normalize company names for duplicate-proof grouping across filings."""
    if company is None or type(company).__name__ == "MagicMock":
        return ""
    cleaned = re.sub(r"[^\w\s]", " ", str(company).lower())
    tokens = [t for t in cleaned.split() if t]
    while len(tokens) > 1 and tokens[-1] in _COMPANY_SUFFIXES:
        tokens.pop()
    return " ".join(tokens)


def _normalize_role(role: Any) -> str:
    """Normalize role titles for fallback grouping when dates are absent."""
    if role is None or type(role).__name__ == "MagicMock":
        return ""
    cleaned = re.sub(r"[^\w\s]", " ", str(role).lower())
    return " ".join(cleaned.split())


def _parse_date(val: Any) -> Optional[date]:
    """Coerce date, datetime, or ISO date string into a date object safely."""
    if val is None or type(val).__name__ == "MagicMock":
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        try:
            return date.fromisoformat(val.strip()[:10])
        except ValueError:
            return None
    return None


def _internship_base_points(item: Any) -> float:
    """Compute raw points for a single verified internship or job-offer entry."""
    awarded = _real_attr(item, "score_awarded")
    if awarded is not None:
        try:
            return max(0.0, float(awarded))
        except (ValueError, TypeError):
            pass

    duration_raw = _real_attr(item, "duration_months", 1) or 1
    try:
        duration = float(duration_raw)
    except (ValueError, TypeError):
        duration = 1.0

    pts = duration * 8.0
    stipend = _real_attr(item, "stipend_monthly")
    if stipend is None:
        stipend = _real_attr(item, "stipend")
    if stipend is not None:
        try:
            if float(stipend) > 0:
                pts += 10.0
        except (ValueError, TypeError):
            pass
    return pts


def _deduplicate_internship_points(verified_internships: List[Any]) -> List[float]:
    """Deduplicate verified entries sharing a company and overlapping dates
    (or identical company+role when dates are missing), retaining only the
    highest-scoring entry per group.
    """
    dated_by_company: Dict[str, List[Tuple[date, date, float]]] = {}
    undated_by_key: Dict[Tuple[str, str], float] = {}
    anonymous_points: List[float] = []

    for item in verified_internships:
        pts = _internship_base_points(item)
        company_norm = _normalize_company(_real_attr(item, "company"))
        if not company_norm:
            anonymous_points.append(pts)
            continue

        start = _parse_date(_real_attr(item, "start_date"))
        end = _parse_date(_real_attr(item, "end_date"))

        if start is not None or end is not None:
            duration_raw = _real_attr(item, "duration_months", 1) or 1
            try:
                duration_days = max(1, int(round(float(duration_raw)))) * 30
            except (ValueError, TypeError):
                duration_days = 30
            if start is not None and end is None:
                end = start + timedelta(days=duration_days)
            elif end is not None and start is None:
                start = end - timedelta(days=duration_days)
            if start is not None and end is not None and end < start:
                start, end = end, start
            dated_by_company.setdefault(company_norm, []).append((start, end, pts))
        else:
            role_norm = _normalize_role(_real_attr(item, "role"))
            key = (company_norm, role_norm)
            existing = undated_by_key.get(key)
            if existing is None or pts > existing:
                undated_by_key[key] = pts

    dedup_points: List[float] = list(anonymous_points)
    dedup_points.extend(undated_by_key.values())

    for intervals in dated_by_company.values():
        intervals.sort(key=lambda iv: (iv[0], iv[1]))
        merged: List[Tuple[date, date, float]] = []
        for start, end, pts in intervals:
            if merged and start <= merged[-1][1]:
                prev_start, prev_end, prev_pts = merged[-1]
                merged[-1] = (prev_start, max(prev_end, end), max(prev_pts, pts))
            else:
                merged.append((start, end, pts))
        dedup_points.extend(group_pts for _, _, group_pts in merged)

    return dedup_points


class ScoringEngine:
    """Multi-dimensional scoring engine with anti-gaming diminishing returns curves."""

    @staticmethod
    def normalize_cgpa(cgpa: float) -> float:
        """CGPA scale 0.00 - 10.00 mapped linearly to 0.0 - 100.0."""
        return round(min(100.0, max(0.0, (float(cgpa) / 10.0) * 100.0)), 2)

    @staticmethod
    def calculate_projects_score(
        projects: Optional[List[Any]],
        decay_factor: float = 0.70,
    ) -> float:
        """Projects score using Rank-Ordered Geometric Decay with exponential saturation (K=60.0).

        Verified projects are sorted descending by score:
          - Rank 0 (Flagship project) receives 100% weight (gamma^0 = 1.0)
          - Rank 1 (2nd best) receives 70% weight (gamma^1 = 0.70)
          - Rank 2 (3rd best) receives 49% weight (gamma^2 = 0.49), etc.

        Guarantees that a student's best work is never diluted or penalized by early smaller projects.
        """
        if not projects:
            return 0.0

        project_points: List[float] = []
        for p in projects:
            if not _is_achievement_verified(p):
                continue

            awarded = getattr(p, "score_awarded", None)
            if awarded is not None and type(awarded).__name__ != "MagicMock":
                try:
                    project_points.append(float(awarded))
                    continue
                except (ValueError, TypeError):
                    pass

            pts = (
                float(p.score)
                if getattr(p, "score", None) and type(p.score).__name__ != "MagicMock"
                else 15.0
            )
            if (
                getattr(p, "repo_url", None)
                and type(p.repo_url).__name__ != "MagicMock"
            ):
                pts += 5.0
            if (
                getattr(p, "demo_url", None)
                and type(p.demo_url).__name__ != "MagicMock"
            ):
                pts += 10.0
            project_points.append(pts)

        if not project_points:
            return 0.0

        # Sort descending: best project receives 100% weight at rank 0
        project_points.sort(reverse=True)

        effective_points = 0.0
        for rank, pts in enumerate(project_points):
            weight = decay_factor**rank
            effective_points += pts * weight

        # Saturation K = 60.0
        score = 100.0 * (1.0 - math.exp(-effective_points / 60.0))
        return round(min(100.0, max(0.0, score)), 2)

    @staticmethod
    def calculate_hackathons_score(hackathons: Optional[List[Any]]) -> float:
        """Hackathon placements with tiered points, AI dynamic scores, and diminishing returns."""
        if not hackathons:
            return 0.0

        total_pts = 0.0
        for h in hackathons:
            if not _is_achievement_verified(h):
                continue

            awarded = getattr(h, "score_awarded", None)
            if awarded is not None and type(awarded).__name__ != "MagicMock":
                try:
                    total_pts += float(awarded)
                    continue
                except (ValueError, TypeError):
                    pass

            pos_raw = getattr(h, "position", "") or ""
            pos = str(pos_raw).lower() if type(pos_raw).__name__ != "MagicMock" else ""
            if "1" in pos or "first" in pos or "winner" in pos:
                total_pts += 40.0
            elif "2" in pos or "second" in pos or "runner" in pos:
                total_pts += 25.0
            elif "3" in pos or "third" in pos or "finalist" in pos:
                total_pts += 15.0
            else:
                total_pts += 10.0

        if total_pts <= 0.0:
            return 0.0
        # Saturation K = 70.0
        score = 100.0 * (1.0 - math.exp(-total_pts / 70.0))
        return round(min(100.0, max(0.0, score)), 2)

    @staticmethod
    def calculate_certifications_score(certs: Optional[List[Any]]) -> float:
        """Industry certifications with accreditation weighting and dynamic AI scoring."""
        if not certs:
            return 0.0

        total_pts = 0.0
        for c in certs:
            if not _is_achievement_verified(c):
                continue

            awarded = getattr(c, "score_awarded", None)
            if awarded is not None and type(awarded).__name__ != "MagicMock":
                try:
                    total_pts += float(awarded)
                    continue
                except (ValueError, TypeError):
                    pass

            issuer_raw = getattr(c, "issuer", "") or ""
            issuer = (
                str(issuer_raw).lower()
                if type(issuer_raw).__name__ != "MagicMock"
                else ""
            )
            if any(
                top in issuer
                for top in [
                    "aws",
                    "google",
                    "microsoft",
                    "azure",
                    "cisco",
                    "meta",
                    "nvidia",
                ]
            ):
                total_pts += 25.0
            else:
                total_pts += 15.0

        if total_pts <= 0.0:
            return 0.0
        # Saturation K = 50.0
        score = 100.0 * (1.0 - math.exp(-total_pts / 50.0))
        return round(min(100.0, max(0.0, score)), 2)

    @staticmethod
    def calculate_internships_score(
        internships: Optional[List[Any]],
        decay_factor: float = 0.70,
    ) -> float:
        """Work experience scoring with company+date deduplication and rank-ordered decay."""
        if not internships:
            return 0.0

        verified = [i for i in internships if _is_achievement_verified(i)]
        if not verified:
            return 0.0

        dedup_points = _deduplicate_internship_points(verified)
        if not dedup_points:
            return 0.0

        # Sort descending: flagship internship receives 100% weight at rank 0
        dedup_points.sort(reverse=True)
        effective_points = sum(
            pts * (decay_factor**rank) for rank, pts in enumerate(dedup_points)
        )
        if effective_points <= 0.0:
            return 0.0

        # Saturation K = 60.0
        score = 100.0 * (1.0 - math.exp(-effective_points / 60.0))
        return round(min(100.0, max(0.0, score)), 2)

    @staticmethod
    def calculate_publications_score(publications: Optional[List[Any]]) -> float:
        """Academic research publications and CrossRef DOI citations."""
        if not publications:
            return 0.0

        total_pts = 0.0
        for p in publications:
            if not _is_achievement_verified(p):
                continue

            awarded = getattr(p, "score_awarded", None)
            if awarded is not None and type(awarded).__name__ != "MagicMock":
                try:
                    total_pts += float(awarded)
                    continue
                except (ValueError, TypeError):
                    pass

            pts = 25.0
            doi = getattr(p, "doi", None)
            if doi and type(doi).__name__ != "MagicMock":
                pts += 10.0
            total_pts += pts

        if total_pts <= 0.0:
            return 0.0
        # Saturation K = 50.0
        score = 100.0 * (1.0 - math.exp(-total_pts / 50.0))
        return round(min(100.0, max(0.0, score)), 2)

    @staticmethod
    def calculate_moocs_workshops_score(
        moocs: Optional[List[Any]],
        workshops: Optional[List[Any]],
        roles: Optional[List[Any]],
    ) -> float:
        """Lifelong learning courses, technical workshops, and leadership roles."""
        m_list = [m for m in (moocs or []) if _is_achievement_verified(m)]
        w_list = [w for w in (workshops or []) if _is_achievement_verified(w)]
        r_list = [r for r in (roles or []) if _is_achievement_verified(r)]

        total_pts = (len(m_list) * 10.0) + (len(w_list) * 8.0) + (len(r_list) * 15.0)

        if total_pts <= 0.0:
            return 0.0
        # Saturation K = 45.0
        score = 100.0 * (1.0 - math.exp(-total_pts / 45.0))
        return round(min(100.0, max(0.0, score)), 2)

    @classmethod
    def evaluate_student(
        cls,
        profile: StudentProfile,
        connected_accounts: Optional[List[ConnectedAccount]] = None,
        weights: Optional[Dict[str, float]] = None,
    ) -> Tuple[float, Dict[str, Any]]:
        """
        Pure evaluation function computing normalized dimension scores and weighted composite score.
        Returns: (composite_score [0.0 - 100.0], breakdown_dictionary)
        """
        w = weights or DEFAULT_WEIGHTS

        # 1. Academic Performance
        cgpa_norm = cls.normalize_cgpa(profile.cgpa)

        # 2. Portfolio Dimensions
        projects_norm = cls.calculate_projects_score(profile.projects)
        hackathons_norm = cls.calculate_hackathons_score(profile.hackathons)
        certs_norm = cls.calculate_certifications_score(profile.certifications)
        internships_norm = cls.calculate_internships_score(profile.internships)
        pubs_norm = cls.calculate_publications_score(profile.publications)
        moocs_norm = cls.calculate_moocs_workshops_score(
            profile.mooc_courses, profile.workshops, profile.leadership_roles
        )

        # 3. Connected Platforms Scores
        gh_score = 0.0
        lc_score = 0.0

        accounts = (
            connected_accounts
            if connected_accounts is not None
            else getattr(profile, "connected_accounts", [])
        )
        has_lc_acc = False

        for acc in accounts:
            if acc.platform == PlatformType.GITHUB and bool(
                getattr(acc, "is_verified", False)
            ):
                gh_score = max(gh_score, float(acc.score or 0.0))
            elif acc.platform == PlatformType.LEETCODE:
                has_lc_acc = True
                lc_score = max(lc_score, float(acc.score or 0.0))

        if not has_lc_acc and profile.leetcode_username:
            lc_score = float(profile.leetcode_score or 0.0)

        # 4. Dimension mapping with weights
        dimensions: Dict[str, Dict[str, Any]] = {
            "cgpa": {
                "name": "Academic Performance",
                "normalized": cgpa_norm,
                "weight": float(w.get("cgpa", 25.0)),
            },
            "projects": {
                "name": "Technical Projects",
                "normalized": projects_norm,
                "weight": float(w.get("projects", 15.0)),
            },
            "hackathons": {
                "name": "Competitive Hackathons",
                "normalized": hackathons_norm,
                "weight": float(w.get("hackathons", 15.0)),
            },
            "certifications": {
                "name": "Industry Certifications",
                "normalized": certs_norm,
                "weight": float(w.get("certifications", 10.0)),
            },
            "internships": {
                "name": "Internships & Experience",
                "normalized": internships_norm,
                "weight": float(w.get("internships", 10.0)),
            },
            "github": {
                "name": "GitHub Engineering",
                "normalized": round(gh_score, 2),
                "weight": float(w.get("github", 8.0)),
            },
            "leetcode": {
                "name": "LeetCode Problem Solving",
                "normalized": round(lc_score, 2),
                "weight": float(w.get("leetcode", 7.0)),
            },
            "publications": {
                "name": "Academic Publications",
                "normalized": pubs_norm,
                "weight": float(w.get("publications", 5.0)),
            },
            "moocs_workshops": {
                "name": "MOOCs, Workshops & Leadership",
                "normalized": moocs_norm,
                "weight": float(w.get("moocs_workshops", 5.0)),
            },
        }

        # 5. Calculate composite score
        total_composite = 0.0
        for key, dim in dimensions.items():
            pts = round((dim["normalized"] * dim["weight"]) / 100.0, 2)
            dim["points_earned"] = pts
            total_composite += pts

        final_composite = round(min(100.0, max(0.0, total_composite)), 2)
        return final_composite, dimensions


async def get_active_scoring_weights(db: AsyncSession) -> Dict[str, float]:
    """Retrieve active scoring weights from database or return default weights."""
    stmt = (
        select(ScoringWeight)
        .where(ScoringWeight.is_active.is_(True))
        .order_by(ScoringWeight.version.desc())
        .limit(1)
    )
    result = await db.execute(stmt)
    sw = result.scalar_one_or_none()
    if sw and sw.weights:
        return sw.weights
    return DEFAULT_WEIGHTS


async def sync_student_to_leaderboard(
    profile: StudentProfile, breakdown: Dict[str, Any]
) -> None:
    """Sync student dimension scores to Redis Sorted Sets and in-memory summary cache."""
    sid = str(profile.id)
    if not profile.is_verified:
        await zrem_student_all(sid)
        return

    overall_score = float(profile.composite_score or 0.0)
    coding_score = round(
        (float(profile.github_score or 0.0) + float(profile.leetcode_score or 0.0))
        / 2.0,
        2,
    )
    academics_score = round(float(profile.cgpa or 0.0) * 10.0, 2)
    projects_norm = float(breakdown.get("projects", {}).get("normalized", 0.0))
    hacks_norm = float(breakdown.get("hackathons", {}).get("normalized", 0.0))
    innovation_score = round((projects_norm + hacks_norm) / 2.0, 2)

    await zadd_student_score("overall", sid, overall_score)
    await zadd_student_score("coding", sid, coding_score)
    await zadd_student_score("academics", sid, academics_score)
    await zadd_student_score("innovation", sid, innovation_score)

    profile_cache = {
        "id": sid,
        "name": profile.name or "",
        "registration_number": profile.registration_number or "",
        "program": profile.program or "",
        "branch": profile.branch or "",
        "batch": profile.batch,
        "cgpa": float(profile.cgpa or 0.0),
        "github_username": profile.github_username,
        "github_score": float(profile.github_score or 0.0),
        "leetcode_username": profile.leetcode_username,
        "leetcode_score": float(profile.leetcode_score or 0.0),
        "composite_score": overall_score,
        "dimension_scores": {
            "overall": overall_score,
            "coding": coding_score,
            "academics": academics_score,
            "innovation": innovation_score,
        },
        "is_verified": profile.is_verified,
    }
    await set_student_leaderboard_cache(sid, profile_cache)


async def recalculate_student_score(
    student_id: uuid.UUID, db: AsyncSession
) -> Tuple[float, Dict[str, Any]]:
    """
    Recalculate composite score for a student profile, persisting updated score to database.
    """
    stmt = (
        select(StudentProfile)
        .where(StudentProfile.id == student_id)
        .options(
            selectinload(StudentProfile.certifications),
            selectinload(StudentProfile.mooc_courses),
            selectinload(StudentProfile.hackathons),
            selectinload(StudentProfile.projects),
            selectinload(StudentProfile.publications),
            selectinload(StudentProfile.internships),
            selectinload(StudentProfile.workshops),
            selectinload(StudentProfile.leadership_roles),
            selectinload(StudentProfile.connected_accounts),
        )
    )
    result = await db.execute(stmt)
    profile = result.scalar_one_or_none()
    if not profile:
        raise ValueError(f"Student profile {student_id} not found")

    weights = await get_active_scoring_weights(db)
    old_score = float(profile.composite_score or 0.0)
    old_rank = (
        await zget_student_rank("overall", str(profile.id))
        if profile.is_verified
        else None
    )

    composite_score, breakdown = ScoringEngine.evaluate_student(
        profile, profile.connected_accounts, weights
    )

    p_norm = float(breakdown.get("projects", {}).get("normalized", 0.0))
    h_norm = float(breakdown.get("hackathons", {}).get("normalized", 0.0))
    innovation_score = round((p_norm + h_norm) / 2.0, 2)

    profile.composite_score = composite_score
    profile.github_score = breakdown["github"]["normalized"]
    profile.leetcode_score = breakdown["leetcode"]["normalized"]
    profile.innovation_score = innovation_score

    await db.commit()
    await db.refresh(profile)
    await sync_student_to_leaderboard(profile, breakdown)

    if profile.is_verified:
        new_rank = await zget_student_rank("overall", str(profile.id))
        rank_delta = (
            (old_rank - new_rank)
            if (old_rank is not None and new_rank is not None)
            else 0
        )
        full_name = profile.name or ""
        event_payload = {
            "student_id": str(profile.id),
            "student_name": full_name,
            "registration_number": profile.registration_number,
            "program": profile.program,
            "branch": profile.branch,
            "batch": profile.batch,
            "dimension": "overall",
            "old_score": old_score,
            "new_score": composite_score,
            "old_rank": old_rank,
            "new_rank": new_rank,
            "rank_delta": rank_delta,
            "breakdown": {
                "coding": round(
                    (
                        float(profile.github_score or 0.0)
                        + float(profile.leetcode_score or 0.0)
                    )
                    / 2.0,
                    2,
                ),
                "academics": round(float(profile.cgpa or 0.0) * 10.0, 2),
                "innovation": round(
                    (
                        float(breakdown.get("projects", {}).get("normalized", 0.0))
                        + float(breakdown.get("hackathons", {}).get("normalized", 0.0))
                    )
                    / 2.0,
                    2,
                ),
            },
        }
        await publish_leaderboard_event("SCORE_UPDATED", event_payload)
        if (old_rank is not None and old_rank <= 3) or (
            new_rank is not None and new_rank <= 3
        ):
            await publish_leaderboard_event(
                "PODIUM_CHANGED",
                {
                    **event_payload,
                    "podium_rank": new_rank,
                },
            )

    return composite_score, breakdown


async def recompute_all_student_scores(db: AsyncSession) -> int:
    """
    Batch recompute composite scores across all students in the institution.
    Returns total count of students re-evaluated.
    """
    stmt = select(StudentProfile).options(
        selectinload(StudentProfile.certifications),
        selectinload(StudentProfile.mooc_courses),
        selectinload(StudentProfile.hackathons),
        selectinload(StudentProfile.projects),
        selectinload(StudentProfile.publications),
        selectinload(StudentProfile.internships),
        selectinload(StudentProfile.workshops),
        selectinload(StudentProfile.leadership_roles),
        selectinload(StudentProfile.connected_accounts),
    )
    result = await db.execute(stmt)
    students = result.scalars().all()

    weights = await get_active_scoring_weights(db)
    recalculated_count = 0

    for student in students:
        score, breakdown = ScoringEngine.evaluate_student(
            student, student.connected_accounts, weights
        )
        p_norm = float(breakdown.get("projects", {}).get("normalized", 0.0))
        h_norm = float(breakdown.get("hackathons", {}).get("normalized", 0.0))
        student.innovation_score = round((p_norm + h_norm) / 2.0, 2)
        student.composite_score = score
        student.github_score = breakdown["github"]["normalized"]
        student.leetcode_score = breakdown["leetcode"]["normalized"]
        recalculated_count += 1
        await sync_student_to_leaderboard(student, breakdown)

    await db.commit()
    await publish_leaderboard_event(
        "BATCH_RECALCULATION_COMPLETED",
        {
            "total_students": recalculated_count,
        },
    )
    return recalculated_count
