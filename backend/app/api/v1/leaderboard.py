import math
import uuid
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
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
from app.models.user import StudentProfile, User, UserRole
from app.schemas.leaderboard import (
    LeaderboardDimension,
    LeaderboardResponse,
    LeaderboardStudentItem,
    MyRankResponse,
    PodiumResponse,
    PublicStudentShowcase,
)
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


def _compute_badges(profile: StudentProfile, rank: Optional[int] = None) -> List[str]:
    """Compute highlight badges for a student."""
    badges: List[str] = []
    if rank == 1:
        badges.append("Rank #1")
    elif rank == 2:
        badges.append("Rank #2")
    elif rank == 3:
        badges.append("Rank #3")

    if float(profile.cgpa or 0.0) >= 9.0:
        badges.append("Dean's List")
    if float(profile.github_score or 0.0) >= 60.0:
        badges.append("Open Source Star")
    if float(profile.leetcode_score or 0.0) >= 60.0:
        badges.append("Algorithm Ace")
    if hasattr(profile, "hackathons") and profile.hackathons:
        badges.append("Hackathon Winner")
    if hasattr(profile, "certifications") and profile.certifications:
        badges.append("Certified Engineer")
    if hasattr(profile, "publications") and profile.publications:
        badges.append("Published Researcher")

    return badges[:3]


def _build_item(
    profile: StudentProfile,
    rank: int,
    dimension: LeaderboardDimension,
) -> LeaderboardStudentItem:
    """Transform student ORM profile to ranked leaderboard item."""
    dim_score = _calculate_dimension_score(profile, dimension)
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
        top_badges=_compute_badges(profile, rank),
    )


def _serialize_profile_for_cache(profile: StudentProfile) -> dict:
    static_badges: List[str] = []
    if float(profile.cgpa or 0.0) >= 9.0:
        static_badges.append("Dean's List")
    if float(profile.github_score or 0.0) >= 60.0:
        static_badges.append("Open Source Star")
    if float(profile.leetcode_score or 0.0) >= 60.0:
        static_badges.append("Algorithm Ace")
    if hasattr(profile, "hackathons") and profile.hackathons:
        static_badges.append("Hackathon Winner")
    if hasattr(profile, "certifications") and profile.certifications:
        static_badges.append("Certified Engineer")
    if hasattr(profile, "publications") and profile.publications:
        static_badges.append("Published Researcher")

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
        "static_badges": static_badges,
    }


def _build_item_from_cache(
    cached: dict,
    rank: int,
    dimension: LeaderboardDimension,
    score: Optional[float] = None,
) -> LeaderboardStudentItem:
    badges: List[str] = []
    if rank == 1:
        badges.append("Rank #1")
    elif rank == 2:
        badges.append("Rank #2")
    elif rank == 3:
        badges.append("Rank #3")
    badges.extend(cached.get("static_badges", []))
    top_badges = badges[:3]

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
        top_badges=top_badges,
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


def _get_ordering(dimension: LeaderboardDimension):
    """Determine SQL ordering clause based on requested dimension."""
    if dimension == LeaderboardDimension.CODING:
        return (
            (StudentProfile.github_score + StudentProfile.leetcode_score) / 2.0
        ).desc()
    elif dimension == LeaderboardDimension.ACADEMICS:
        return StudentProfile.cgpa.desc()
    elif dimension == LeaderboardDimension.INNOVATION:
        return StudentProfile.innovation_score.desc()
    else:
        return StudentProfile.composite_score.desc()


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
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db),
):
    """
    Public leaderboard endpoint returning ranked verified students.
    Supports 4 dimensions (Overall, Coding, Academics, Innovation) and multi-field cohort filters.
    Utilizes Redis Sorted Sets for sub-millisecond O(log N + M) retrieval when unconstrained.
    """
    # 1. Fast path: Redis ZSET for unfiltered public queries (sub-ms, zero relational disk I/O)
    if not (program or branch or batch or search):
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
    order_clause = _get_ordering(dimension)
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
        _build_item(student, rank=offset + idx + 1, dimension=dimension)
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
    db: AsyncSession = Depends(get_db),
):
    """Retrieve top 3 podium entries (Gold, Silver, Bronze) for the active filters."""
    # Fast path: Redis ZSET for unfiltered podium (sub-ms, zero relational disk I/O)
    if not (program or branch or batch):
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
    # 1. Overall rank from Redis Sorted Set or fallback to DB
    overall_rank = await zget_student_rank(dimension.value, str(current_profile.id))
    dim_score = _calculate_dimension_score(current_profile, dimension)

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
            StudentProfile.composite_score > current_profile.composite_score,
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
            StudentProfile.composite_score > current_profile.composite_score,
        )
        higher_cohort = (await db.execute(higher_cohort_stmt)).scalar() or 0
        cohort_rank = higher_cohort + 1

        # Point difference to student directly ahead in cohort
        if cohort_rank > 1:
            next_student_stmt = (
                select(StudentProfile.composite_score)
                .where(
                    *cohort_filter,
                    StudentProfile.composite_score > current_profile.composite_score,
                )
                .order_by(StudentProfile.composite_score.asc())
                .limit(1)
            )
            next_score = (await db.execute(next_student_stmt)).scalar()
            if next_score is not None:
                points_to_next = round(
                    float(next_score) - float(current_profile.composite_score), 2
                )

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
        top_badges=_compute_badges(student, overall_rank),
        breakdown=breakdown,
        certifications=student.certifications,
        hackathons=student.hackathons,
        projects=student.projects,
        publications=student.publications,
        internships=student.internships,
        connected_accounts=student.connected_accounts,
    )
