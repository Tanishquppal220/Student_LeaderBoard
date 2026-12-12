import math
import uuid
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import Float, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_student
from app.core.database import get_db
from app.core.redis import (
    get_multiple_students_leaderboard_cache,
    set_student_leaderboard_cache,
    zget_student_rank,
    zget_top_students,
    zget_total_ranked,
)
from app.models.achievements import VerificationStatus
from app.models.user import StudentProfile, User, UserRole
from app.schemas.leaderboard import (
    LeaderboardDimension,
    LeaderboardResponse,
    LeaderboardStudentItem,
    MyRankResponse,
    PodiumResponse,
    PublicStudentShowcase,
    SemanticMatchItem,
    SemanticMatchRequest,
    SemanticMatchResponse,
)
from app.services.nlp.text_similarity import rank_candidates_hybrid
from app.services.scoring import ScoringEngine, get_active_scoring_weights

router = APIRouter(prefix="/leaderboard", tags=["Leaderboard"])


def _calculate_dimension_score(
    profile: StudentProfile, dimension: LeaderboardDimension
) -> float:
    """Extract or compute normalized score (0.0 - 100.0) for the selected dimension."""
    if dimension == LeaderboardDimension.OVERALL:
        return round(float(profile.composite_score or 0.0), 2)
    elif dimension == LeaderboardDimension.CODING:
        gh = float(profile.github_score or 0.0)
        lc = float(profile.leetcode_score or 0.0)
        return round((gh + lc) / 2.0, 2)
    elif dimension == LeaderboardDimension.ACADEMICS:
        return round(float(profile.cgpa or 0.0) * 10.0, 2)
    elif dimension == LeaderboardDimension.INNOVATION:
        if (
            hasattr(profile, "innovation_score")
            and profile.innovation_score is not None
        ):
            return round(float(profile.innovation_score), 2)
        p_score = (
            ScoringEngine.calculate_projects_score(profile.projects)
            if hasattr(profile, "projects") and profile.projects
            else 0.0
        )
        h_score = (
            ScoringEngine.calculate_hackathons_score(profile.hackathons)
            if hasattr(profile, "hackathons") and profile.hackathons
            else 0.0
        )
        return round((p_score + h_score) / 2.0, 2)
    return round(float(profile.composite_score or 0.0), 2)


def _compute_custom_weighted_score(
    profile: StudentProfile,
    w_coding: float,
    w_academics: float,
    w_innovation: float,
) -> float:
    """Compute normalized 0-100 score across coding, academics, and innovation."""
    total_w = w_coding + w_academics + w_innovation
    if total_w <= 0.0:
        return round(float(profile.composite_score or 0.0), 2)
    coding_score = (
        float(profile.github_score or 0.0) + float(profile.leetcode_score or 0.0)
    ) / 2.0
    academics_score = float(profile.cgpa or 0.0) * 10.0
    innovation_score = _calculate_dimension_score(
        profile, LeaderboardDimension.INNOVATION
    )
    weighted = (
        w_coding * coding_score
        + w_academics * academics_score
        + w_innovation * innovation_score
    ) / total_w
    return round(weighted, 2)


def _build_item(
    profile: StudentProfile,
    rank: int,
    dimension: LeaderboardDimension,
    dimension_score_override: Optional[float] = None,
) -> LeaderboardStudentItem:
    """Transform student ORM profile to ranked leaderboard item."""
    dim_score = (
        dimension_score_override
        if dimension_score_override is not None
        else _calculate_dimension_score(profile, dimension)
    )
    return LeaderboardStudentItem(
        rank=rank,
        id=profile.id,
        name=profile.name,
        registration_number=profile.registration_number,
        program=profile.program,
        branch=profile.branch,
        batch=profile.batch,
        cgpa=float(profile.cgpa),
        github_username=profile.github_username,
        github_score=float(profile.github_score or 0.0),
        leetcode_username=profile.leetcode_username,
        leetcode_score=float(profile.leetcode_score or 0.0),
        composite_score=float(profile.composite_score or 0.0),
        dimension_score=dim_score,
        is_verified=profile.is_verified,
    )


def _serialize_profile_for_cache(profile: StudentProfile) -> dict:
    overall_score = float(profile.composite_score or 0.0)
    coding_score = round(
        (float(profile.github_score or 0.0) + float(profile.leetcode_score or 0.0))
        / 2.0,
        2,
    )
    academics_score = round(float(profile.cgpa or 0.0) * 10.0, 2)
    innovation_score = _calculate_dimension_score(
        profile, LeaderboardDimension.INNOVATION
    )

    return {
        "id": str(profile.id),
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


def _build_item_from_cache(
    cached: dict,
    rank: int,
    dimension: LeaderboardDimension,
    score: Optional[float] = None,
) -> LeaderboardStudentItem:
    dim_score = (
        float(score)
        if score is not None
        else float(
            cached.get("dimension_scores", {}).get(
                dimension.value, cached.get("composite_score", 0.0)
            )
        )
    )

    return LeaderboardStudentItem(
        rank=rank,
        id=uuid.UUID(str(cached["id"])),
        name=cached.get("name", ""),
        registration_number=cached.get("registration_number", ""),
        program=cached.get("program", ""),
        branch=cached.get("branch", ""),
        batch=cached.get("batch", 0),
        cgpa=float(cached.get("cgpa", 0.0)),
        github_username=cached.get("github_username"),
        github_score=float(cached.get("github_score", 0.0)),
        leetcode_username=cached.get("leetcode_username"),
        leetcode_score=float(cached.get("leetcode_score", 0.0)),
        composite_score=float(cached.get("composite_score", 0.0)),
        dimension_score=dim_score,
        is_verified=cached.get("is_verified", True),
    )


async def _hydrate_missing_student_profiles(
    missing_ids: List[str], db: AsyncSession
) -> Dict[str, dict]:
    if not missing_ids:
        return {}
    uuid_ids = [uuid.UUID(sid) for sid in missing_ids]
    stmt = (
        select(StudentProfile)
        .where(StudentProfile.id.in_(uuid_ids))
        .options(
            selectinload(StudentProfile.projects),
            selectinload(StudentProfile.hackathons),
            selectinload(StudentProfile.certifications),
            selectinload(StudentProfile.publications),
        )
    )
    res = await db.execute(stmt)
    profiles = res.scalars().all()
    hydrated: Dict[str, dict] = {}
    for p in profiles:
        sid = str(p.id)
        data = _serialize_profile_for_cache(p)
        await set_student_leaderboard_cache(sid, data)
        hydrated[sid] = data
    return hydrated


def _get_sort_expression(
    dimension: LeaderboardDimension,
    sort_by: Optional[str] = None,
    custom_weights: Optional[tuple[float, float, float]] = None,
):
    """Determine primary SQL sort expression from sort_by, custom weights, or dimension."""
    if sort_by and sort_by != "dimension":
        if sort_by == "composite":
            return StudentProfile.composite_score
        elif sort_by == "cgpa":
            return StudentProfile.cgpa
        elif sort_by == "github":
            return StudentProfile.github_score
        elif sort_by == "leetcode":
            return StudentProfile.leetcode_score
        elif sort_by == "innovation":
            return StudentProfile.innovation_score

    if custom_weights is not None:
        wc, wa, wi = custom_weights
        total_w = wc + wa + wi
        if total_w > 0.0:
            coding_expr = (
                func.coalesce(StudentProfile.github_score, 0.0)
                + func.coalesce(StudentProfile.leetcode_score, 0.0)
            ) / 2.0
            academics_expr = (
                cast(func.coalesce(StudentProfile.cgpa, 0.0), Float) * 10.0
            )
            innovation_expr = func.coalesce(StudentProfile.innovation_score, 0.0)
            return (
                wc * coding_expr + wa * academics_expr + wi * innovation_expr
            ) / total_w

    if dimension == LeaderboardDimension.CODING:
        return (
            func.coalesce(StudentProfile.github_score, 0.0)
            + func.coalesce(StudentProfile.leetcode_score, 0.0)
        ) / 2.0
    elif dimension == LeaderboardDimension.ACADEMICS:
        return StudentProfile.cgpa
    elif dimension == LeaderboardDimension.INNOVATION:
        return StudentProfile.innovation_score
    else:
        return StudentProfile.composite_score


def _get_ordering(
    dimension: LeaderboardDimension,
    sort_by: Optional[str] = None,
    sort_order: str = "desc",
    custom_weights: Optional[tuple[float, float, float]] = None,
):
    """Determine SQL ordering clause based on requested dimension, sort_by, or custom weights."""
    expr = _get_sort_expression(
        dimension, sort_by=sort_by, custom_weights=custom_weights
    )
    return expr.asc() if sort_order == "asc" else expr.desc()


@router.get(
    "",
    response_model=LeaderboardResponse,
    summary="Retrieve paginated leaderboard with dimension and cohort filters",
)
async def get_leaderboard(
    dimension: LeaderboardDimension = Query(
        LeaderboardDimension.OVERALL, description="Leaderboard evaluation dimension"
    ),
    program: Optional[str] = Query(
        None, description="Filter by academic program (e.g. BTech)"
    ),
    branch: Optional[str] = Query(
        None, description="Filter by department branch (e.g. CSE)"
    ),
    batch: Optional[int] = Query(
        None, description="Filter by graduation year batch (e.g. 2028)"
    ),
    search: Optional[str] = Query(
        None, description="Search by name or registration number"
    ),
    min_cgpa: Optional[float] = Query(
        None, ge=0.0, le=10.0, description="Minimum CGPA cutoff (0.0 - 10.0)"
    ),
    sort_by: Optional[str] = Query(
        None,
        pattern="^(dimension|composite|cgpa|github|leetcode|innovation)$",
        description="Sort field override",
    ),
    sort_order: str = Query(
        "desc",
        pattern="^(asc|desc)$",
        description="Sort direction (asc or desc)",
    ),
    w_coding: Optional[float] = Query(
        None, ge=0.0, le=100.0, description="Custom weight for Coding dimension"
    ),
    w_academics: Optional[float] = Query(
        None, ge=0.0, le=100.0, description="Custom weight for Academics (CGPA) dimension"
    ),
    w_innovation: Optional[float] = Query(
        None, ge=0.0, le=100.0, description="Custom weight for Innovation dimension"
    ),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db),
):
    """
    Public leaderboard endpoint returning ranked verified students.
    Supports 4 dimensions (Overall, Coding, Academics, Innovation), cohort & CGPA filters,
    custom sorting, and custom normalized weighting across Coding, Academics, and Innovation.
    Utilizes Redis Sorted Sets for sub-millisecond O(log N + M) retrieval when unconstrained.
    """
    wc = float(w_coding or 0.0)
    wa = float(w_academics or 0.0)
    wi = float(w_innovation or 0.0)
    has_custom_weights = (wc + wa + wi) > 0.0
    has_custom_sort = (sort_order != "desc") or (
        sort_by is not None and sort_by != "dimension"
    )

    # 1. Fast path: Redis ZSET for unfiltered public queries (sub-ms, zero relational disk I/O)
    if not (
        program
        or branch
        or batch
        or search
        or min_cgpa is not None
        or has_custom_sort
        or has_custom_weights
    ):
        redis_total = await zget_total_ranked(dimension.value)
        if redis_total > 0:
            offset = (page - 1) * size
            if offset >= redis_total:
                pages = math.ceil(redis_total / size) if size > 0 else 0
                return LeaderboardResponse(
                    items=[],
                    total=redis_total,
                    page=page,
                    size=size,
                    pages=pages,
                    dimension=dimension,
                )

            ranked_entries = await zget_top_students(
                dimension.value, offset=offset, limit=size
            )
            if ranked_entries:
                student_ids = [sid for sid, _ in ranked_entries]
                cached_profiles = await get_multiple_students_leaderboard_cache(
                    student_ids
                )

                missing_ids = [
                    sid
                    for sid, prof in zip(student_ids, cached_profiles)
                    if prof is None
                ]
                hydrated_map: Dict[str, dict] = {}
                if missing_ids:
                    hydrated_map = await _hydrate_missing_student_profiles(
                        missing_ids, db
                    )

                profile_by_id: Dict[str, dict] = {}
                for prof in cached_profiles:
                    if prof and "id" in prof:
                        profile_by_id[str(prof["id"])] = prof
                profile_by_id.update(hydrated_map)

                items = []
                for idx, (sid, score) in enumerate(ranked_entries):
                    prof_data = profile_by_id.get(sid)
                    if prof_data:
                        rank = offset + idx + 1
                        items.append(
                            _build_item_from_cache(
                                prof_data,
                                rank=rank,
                                dimension=dimension,
                                score=score,
                            )
                        )

                if len(items) == len(ranked_entries):
                    pages = math.ceil(redis_total / size) if size > 0 else 0
                    return LeaderboardResponse(
                        items=items,
                        total=redis_total,
                        page=page,
                        size=size,
                        pages=pages,
                        dimension=dimension,
                    )

    # 2. Relational fallback / cohort & text search filter path
    query = select(StudentProfile).where(StudentProfile.is_verified.is_(True))

    if program:
        query = query.where(
            func.lower(StudentProfile.program) == program.lower().strip()
        )
    if branch:
        query = query.where(func.lower(StudentProfile.branch) == branch.lower().strip())
    if batch:
        query = query.where(StudentProfile.batch == batch)
    if min_cgpa is not None:
        query = query.where(StudentProfile.cgpa >= min_cgpa)
    if search:
        s = f"%{search.strip().lower()}%"
        query = query.where(
            or_(
                func.lower(StudentProfile.name).ilike(s),
                StudentProfile.registration_number.ilike(s),
                func.lower(StudentProfile.github_username).ilike(s),
            )
        )

    # 1. Total count
    count_stmt = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    # 2. Ordering & pagination
    custom_weights = (wc, wa, wi) if has_custom_weights else None
    order_clause = _get_ordering(
        dimension,
        sort_by=sort_by,
        sort_order=sort_order,
        custom_weights=custom_weights,
    )
    offset = (page - 1) * size

    paginated_query = (
        query.options(
            selectinload(StudentProfile.projects),
            selectinload(StudentProfile.hackathons),
            selectinload(StudentProfile.certifications),
            selectinload(StudentProfile.publications),
        )
        .order_by(
            order_clause, StudentProfile.created_at.asc(), StudentProfile.id.asc()
        )
        .offset(offset)
        .limit(size)
    )

    result = await db.execute(paginated_query)
    students = result.scalars().all()

    items = [
        _build_item(
            student,
            rank=offset + idx + 1,
            dimension=dimension,
            dimension_score_override=(
                _compute_custom_weighted_score(student, wc, wa, wi)
                if has_custom_weights
                else None
            ),
        )
        for idx, student in enumerate(students)
    ]

    pages = math.ceil(total / size) if size > 0 else 0

    return LeaderboardResponse(
        items=items,
        total=total,
        page=page,
        size=size,
        pages=pages,
        dimension=dimension,
    )


@router.get(
    "/podium",
    response_model=PodiumResponse,
    summary="Get Top 3 students for current dimension and cohort filter",
)
async def get_podium(
    dimension: LeaderboardDimension = Query(
        LeaderboardDimension.OVERALL, description="Leaderboard evaluation dimension"
    ),
    program: Optional[str] = Query(None, description="Filter by academic program"),
    branch: Optional[str] = Query(None, description="Filter by department branch"),
    batch: Optional[int] = Query(None, description="Filter by graduation year batch"),
    min_cgpa: Optional[float] = Query(
        None, ge=0.0, le=10.0, description="Minimum CGPA cutoff (0.0 - 10.0)"
    ),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve top 3 podium entries (Gold, Silver, Bronze) for the active filters."""
    # Fast path: Redis ZSET for unfiltered podium (sub-ms, zero relational disk I/O)
    if not (program or branch or batch or min_cgpa is not None):
        top_3_entries = await zget_top_students(dimension.value, offset=0, limit=3)
        if top_3_entries:
            student_ids = [sid for sid, _ in top_3_entries]
            cached_profiles = await get_multiple_students_leaderboard_cache(student_ids)
            missing_ids = [
                sid for sid, prof in zip(student_ids, cached_profiles) if prof is None
            ]
            hydrated_map: Dict[str, dict] = {}
            if missing_ids:
                hydrated_map = await _hydrate_missing_student_profiles(missing_ids, db)

            profile_by_id: Dict[str, dict] = {}
            for prof in cached_profiles:
                if prof and "id" in prof:
                    profile_by_id[str(prof["id"])] = prof
            profile_by_id.update(hydrated_map)

            podium_items = []
            for idx, (sid, score) in enumerate(top_3_entries):
                prof_data = profile_by_id.get(sid)
                if prof_data:
                    podium_items.append(
                        _build_item_from_cache(
                            prof_data,
                            rank=idx + 1,
                            dimension=dimension,
                            score=score,
                        )
                    )

            if len(podium_items) == len(top_3_entries):
                return PodiumResponse(
                    dimension=dimension,
                    rank_1=podium_items[0] if len(podium_items) > 0 else None,
                    rank_2=podium_items[1] if len(podium_items) > 1 else None,
                    rank_3=podium_items[2] if len(podium_items) > 2 else None,
                )

    # Relational fallback
    query = select(StudentProfile).where(StudentProfile.is_verified.is_(True))

    if program:
        query = query.where(
            func.lower(StudentProfile.program) == program.lower().strip()
        )
    if branch:
        query = query.where(func.lower(StudentProfile.branch) == branch.lower().strip())
    if batch:
        query = query.where(StudentProfile.batch == batch)
    if min_cgpa is not None:
        query = query.where(StudentProfile.cgpa >= min_cgpa)

    order_clause = _get_ordering(dimension)
    podium_query = (
        query.options(
            selectinload(StudentProfile.projects),
            selectinload(StudentProfile.hackathons),
            selectinload(StudentProfile.certifications),
            selectinload(StudentProfile.publications),
        )
        .order_by(
            order_clause, StudentProfile.created_at.asc(), StudentProfile.id.asc()
        )
        .limit(3)
    )

    result = await db.execute(podium_query)
    top_3 = result.scalars().all()

    return PodiumResponse(
        dimension=dimension,
        rank_1=_build_item(top_3[0], 1, dimension) if len(top_3) > 0 else None,
        rank_2=_build_item(top_3[1], 2, dimension) if len(top_3) > 1 else None,
        rank_3=_build_item(top_3[2], 3, dimension) if len(top_3) > 2 else None,
    )


@router.get(
    "/rank/me",
    response_model=MyRankResponse,
    summary="Get live rank and cohort standing for authenticated student",
)
async def get_my_rank(
    dimension: LeaderboardDimension = Query(
        LeaderboardDimension.OVERALL, description="Leaderboard dimension"
    ),
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns the student's overall college rank, cohort-specific rank, and points gap to next rank.
    """
    # 1. Overall rank from Redis Sorted Set or fallback to DB using the active dimension
    overall_rank = await zget_student_rank(dimension.value, str(current_profile.id))
    dim_score = _calculate_dimension_score(current_profile, dimension)
    dim_expr = _get_sort_expression(dimension)
    unrounded_sort_values = {
        LeaderboardDimension.ACADEMICS: float(current_profile.cgpa or 0.0),
        LeaderboardDimension.CODING: (
            float(current_profile.github_score or 0.0)
            + float(current_profile.leetcode_score or 0.0)
        )
        / 2.0,
        LeaderboardDimension.INNOVATION: float(current_profile.innovation_score or 0.0),
        LeaderboardDimension.OVERALL: float(current_profile.composite_score or 0.0),
    }
    target_rank_val = unrounded_sort_values.get(dimension, dim_score)

    # 2. Total verified count
    total_verified = await zget_total_ranked(dimension.value)
    if total_verified == 0:
        total_stmt = select(func.count(StudentProfile.id)).where(
            StudentProfile.is_verified.is_(True)
        )
        total_verified = (await db.execute(total_stmt)).scalar() or 0

    # If Redis didn't have rank (e.g. unseeded), compute via SQL
    if overall_rank is None and current_profile.is_verified:
        higher_count_stmt = select(func.count(StudentProfile.id)).where(
            StudentProfile.is_verified.is_(True),
            dim_expr > target_rank_val,
        )
        higher_count = (await db.execute(higher_count_stmt)).scalar() or 0
        overall_rank = higher_count + 1

    # 3. Cohort Standing (same Program, Branch, Batch)
    cohort_filter = [
        StudentProfile.is_verified.is_(True),
        StudentProfile.program == current_profile.program,
        StudentProfile.branch == current_profile.branch,
        StudentProfile.batch == current_profile.batch,
    ]
    cohort_total_stmt = select(func.count(StudentProfile.id)).where(*cohort_filter)
    cohort_total = (await db.execute(cohort_total_stmt)).scalar() or 0

    cohort_rank: Optional[int] = None
    points_to_next: Optional[float] = None

    if current_profile.is_verified:
        higher_cohort_stmt = select(func.count(StudentProfile.id)).where(
            *cohort_filter,
            dim_expr > target_rank_val,
        )
        higher_cohort = (await db.execute(higher_cohort_stmt)).scalar() or 0
        cohort_rank = higher_cohort + 1

        # Point difference to student directly ahead in cohort (on 0-100 scale)
        if cohort_rank > 1:
            next_student_stmt = (
                select(dim_expr)
                .where(
                    *cohort_filter,
                    dim_expr > target_rank_val,
                )
                .order_by(dim_expr.asc())
                .limit(1)
            )
            next_val = (await db.execute(next_student_stmt)).scalar()
            if next_val is not None:
                next_dim_score = (
                    float(next_val) * 10.0
                    if dimension == LeaderboardDimension.ACADEMICS
                    else float(next_val)
                )
                current_dim_raw = (
                    float(target_rank_val) * 10.0
                    if dimension == LeaderboardDimension.ACADEMICS
                    else float(target_rank_val)
                )
                points_to_next = max(0.0, round(next_dim_score - current_dim_raw, 2))

    return MyRankResponse(
        overall_rank=overall_rank,
        cohort_rank=cohort_rank,
        total_verified=total_verified,
        cohort_total=cohort_total,
        composite_score=float(current_profile.composite_score or 0.0),
        dimension_score=dim_score,
        points_to_next=points_to_next,
        program=current_profile.program,
        branch=current_profile.branch,
        batch=current_profile.batch,
    )


@router.get(
    "/students/{id}/public",
    response_model=PublicStudentShowcase,
    summary="Get verified student showcase details (Logged-in users only)",
)
async def get_public_student_showcase(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Authenticated student profile showcase endpoint.
    Accessible to all logged-in students and administrators.
    """
    stmt = (
        select(StudentProfile)
        .where(StudentProfile.id == id)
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
    student = result.scalar_one_or_none()

    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )

    # If student is unverified, only admin or the student themselves can inspect it
    if (
        not student.is_verified
        and current_user.role != UserRole.ADMIN
        and current_user.id != student.user_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This student profile is pending verification and is not yet public.",
        )

    # Compute score breakdown
    weights = await get_active_scoring_weights(db)
    _, breakdown = ScoringEngine.evaluate_student(
        student, student.connected_accounts, weights
    )

    # Compute overall and cohort rank
    overall_rank = await zget_student_rank("overall", str(student.id))
    cohort_rank: Optional[int] = None
    if student.is_verified:
        higher_stmt = select(func.count(StudentProfile.id)).where(
            StudentProfile.is_verified.is_(True),
            StudentProfile.program == student.program,
            StudentProfile.branch == student.branch,
            StudentProfile.batch == student.batch,
            StudentProfile.composite_score > student.composite_score,
        )
        higher = (await db.execute(higher_stmt)).scalar() or 0
        cohort_rank = higher + 1

    return PublicStudentShowcase(
        id=student.id,
        name=student.name,
        registration_number=student.registration_number,
        program=student.program,
        branch=student.branch,
        batch=student.batch,
        cgpa=float(student.cgpa),
        github_username=student.github_username,
        github_score=float(student.github_score or 0.0),
        leetcode_username=student.leetcode_username,
        leetcode_score=float(student.leetcode_score or 0.0),
        composite_score=float(student.composite_score or 0.0),
        overall_rank=overall_rank,
        cohort_rank=cohort_rank,
        breakdown=breakdown,
        certifications=student.certifications,
        hackathons=student.hackathons,
        projects=student.projects,
        publications=student.publications,
        internships=student.internships,
        connected_accounts=student.connected_accounts,
    )


def _is_achievement_verified(record: object) -> bool:
    """Return True when an achievement record carries VERIFIED status."""
    status_val = getattr(record, "verification_status", None)
    if isinstance(status_val, VerificationStatus):
        return status_val == VerificationStatus.VERIFIED
    return str(status_val or "").upper() == VerificationStatus.VERIFIED.value


def _build_student_semantic_candidate(profile: StudentProfile) -> dict:
    """Assemble searchable text and evidence snippets from verified achievements."""
    evidence_texts: List[str] = []

    for proj in getattr(profile, "projects", None) or []:
        if not _is_achievement_verified(proj):
            continue
        parts = [f"Project: {proj.title}"]
        if getattr(proj, "description", None):
            parts.append(str(proj.description).strip())
        tech_stack = getattr(proj, "tech_stack", None) or []
        if tech_stack:
            parts.append(f"Tech: {', '.join(str(t) for t in tech_stack if t)}")
        evidence_texts.append(" | ".join(parts))

    for cert in getattr(profile, "certifications", None) or []:
        if not _is_achievement_verified(cert):
            continue
        evidence_texts.append(f"Certification: {cert.title} ({cert.issuer})")

    for internship in getattr(profile, "internships", None) or []:
        if not _is_achievement_verified(internship):
            continue
        evidence_texts.append(
            f"Internship: {internship.role} at {internship.company}"
        )

    for pub in getattr(profile, "publications", None) or []:
        if not _is_achievement_verified(pub):
            continue
        evidence_texts.append(
            f"Publication: {pub.title} ({pub.journal_or_conference}, {pub.year})"
        )

    return {
        "id": profile.id,
        "profile": profile,
        "text": " ".join(evidence_texts),
        "evidence_texts": evidence_texts,
        "composite_score": float(profile.composite_score or 0.0),
    }


@router.post(
    "/semantic-match",
    response_model=SemanticMatchResponse,
    summary="Semantic search and hybrid ranking over verified student portfolios",
)
async def semantic_match_leaderboard(
    payload: SemanticMatchRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Match a natural-language query or skill stack against verified students'
    verified projects, certifications, internships, and publications using
    hybrid BM25 + TF-IDF cosine similarity blended with composite score.
    """
    query = select(StudentProfile).where(StudentProfile.is_verified.is_(True))

    if payload.program:
        query = query.where(
            func.lower(StudentProfile.program) == payload.program.lower().strip()
        )
    if payload.branch:
        query = query.where(
            func.lower(StudentProfile.branch) == payload.branch.lower().strip()
        )
    if payload.batch is not None:
        query = query.where(StudentProfile.batch == payload.batch)

    query = query.options(
        selectinload(StudentProfile.projects),
        selectinload(StudentProfile.certifications),
        selectinload(StudentProfile.internships),
        selectinload(StudentProfile.publications),
    )

    result = await db.execute(query)
    students = result.scalars().all()

    if not students:
        return SemanticMatchResponse(
            query=payload.query,
            alpha=payload.alpha,
            total_evaluated=0,
            items=[],
        )

    candidates = [_build_student_semantic_candidate(student) for student in students]
    ranked = rank_candidates_hybrid(payload.query, candidates, alpha=payload.alpha)

    items: List[SemanticMatchItem] = []
    for idx, entry in enumerate(ranked[: payload.limit]):
        student: StudentProfile = entry["profile"]
        items.append(
            SemanticMatchItem(
                rank=idx + 1,
                id=student.id,
                name=student.name,
                registration_number=student.registration_number,
                program=student.program,
                branch=student.branch,
                batch=student.batch,
                cgpa=float(student.cgpa),
                composite_score=float(student.composite_score or 0.0),
                semantic_score=float(entry["semantic_score"]),
                final_score=float(entry["final_score"]),
                matched_terms=list(entry["matched_terms"]),
                evidence_snippets=list(entry["evidence_snippets"]),
            )
        )

    return SemanticMatchResponse(
        query=payload.query,
        alpha=payload.alpha,
        total_evaluated=len(students),
        items=items,
    )
