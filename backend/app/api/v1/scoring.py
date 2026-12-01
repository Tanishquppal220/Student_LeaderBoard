import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_admin, require_student
from app.core.database import get_db
from app.core.redis import publish_leaderboard_event
from app.models.scoring import ScoringWeight
from app.models.user import StudentProfile
from app.schemas.scoring import (
    ScoringWeightResponse,
    ScoringWeightsUpdateRequest,
    StudentScoreBreakdownResponse,
)
from app.services.scoring import (
    DEFAULT_WEIGHTS,
    ScoringEngine,
    get_active_scoring_weights,
    recompute_all_student_scores,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/scoring", tags=["Scoring & Formula Configuration"])


@router.get(
    "/weights/active",
    response_model=ScoringWeightResponse,
    summary="Get currently active scoring formula configuration",
)
async def get_active_formula(
    db: AsyncSession = Depends(get_db),
):
    """Retrieve the active institutional weighting formula."""
    stmt = (
        select(ScoringWeight)
        .where(ScoringWeight.is_active.is_(True))
        .order_by(ScoringWeight.version.desc())
        .limit(1)
    )
    result = await db.execute(stmt)
    active = result.scalar_one_or_none()

    if not active:
        # Auto-initialize baseline formula if none exists
        active = ScoringWeight(
            version=1,
            weights=DEFAULT_WEIGHTS,
            is_active=True,
            notes="Institutional baseline scoring formula (Sprint 3)",
        )
        db.add(active)
        await db.commit()
        await db.refresh(active)
        logger.info("Auto-initialized baseline scoring formula version=1")

    return active


@router.get(
    "/weights/history",
    response_model=List[ScoringWeightResponse],
    summary="Get formula revision history (Admin only)",
)
async def get_formula_history(
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """List all historical formula revisions in reverse chronological order."""
    stmt = select(ScoringWeight).order_by(ScoringWeight.version.desc())
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post(
    "/weights",
    response_model=ScoringWeightResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create and activate a new scoring formula (Admin only)",
)
async def update_scoring_formula(
    payload: ScoringWeightsUpdateRequest,
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Deactivate old formula, create a new formula version with validated weights summing to 100%,
    and trigger bulk recalculation of all student scores across the college.
    """
    # 1. Determine next version number
    version_stmt = (
        select(ScoringWeight.version).order_by(ScoringWeight.version.desc()).limit(1)
    )
    v_res = await db.execute(version_stmt)
    latest_v = v_res.scalar_one_or_none() or 0
    next_v = latest_v + 1

    # 2. Deactivate existing active weights
    await db.execute(update(ScoringWeight).values(is_active=False))

    # 3. Create new active formula
    new_weights = ScoringWeight(
        version=next_v,
        weights=payload.weights,
        is_active=True,
        notes=payload.notes or f"Formula revision v{next_v}",
    )
    db.add(new_weights)
    await db.commit()
    await db.refresh(new_weights)

    # 4. Trigger bulk recomputation across all student profiles
    recomputed_count = await recompute_all_student_scores(db)

    await publish_leaderboard_event(
        "FORMULA_UPDATED",
        {
            "version": next_v,
            "notes": new_weights.notes,
            "weights": new_weights.weights,
        },
    )

    logger.info(
        "Scoring formula updated: version=%d recomputed_students=%d",
        next_v,
        recomputed_count,
    )
    return new_weights


@router.post(
    "/recompute-all",
    summary="Bulk recalculate composite scores for all students (Admin only)",
)
async def mass_recompute_scores(
    _=Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Re-evaluate the entire student directory based on the active scoring formula."""
    count = await recompute_all_student_scores(db)
    logger.info("Bulk score recomputation completed: recalculated_students=%d", count)
    return {
        "status": "success",
        "recalculated_students": count,
        "message": f"Successfully recomputed scores for all {count} students in the directory.",
    }


@router.get(
    "/breakdown/me",
    response_model=StudentScoreBreakdownResponse,
    summary="Get authenticated student's transparent score breakdown",
)
async def get_my_score_breakdown(
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve detailed dimensional breakdown explaining exactly how composite score was formed."""
    # Eagerly load all achievements & connected accounts
    stmt = (
        select(StudentProfile)
        .where(StudentProfile.id == current_profile.id)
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
        raise HTTPException(status_code=404, detail="Student profile not found")

    weights = await get_active_scoring_weights(db)
    comp_score, dimensions = ScoringEngine.evaluate_student(
        profile, profile.connected_accounts, weights
    )

    return StudentScoreBreakdownResponse(
        composite_score=comp_score,
        dimensions=dimensions,
    )
