import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user, require_student
from app.core.database import get_db
from app.models.user import StudentProfile
from app.schemas.badge import StudentBadgesResponse
from app.services.badges import evaluate_student_badges

router = APIRouter(prefix="/badges", tags=["Badges & Honors"])


@router.get(
    "/me",
    response_model=StudentBadgesResponse,
    summary="Get authenticated student's full badge collection with progress",
)
async def get_my_badges(
    student_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve full list of 12 institutional badges with unlocked state and progress."""
    stmt = (
        select(StudentProfile)
        .where(StudentProfile.id == student_profile.id)
        .options(
            selectinload(StudentProfile.projects),
            selectinload(StudentProfile.hackathons),
            selectinload(StudentProfile.certifications),
            selectinload(StudentProfile.publications),
        )
    )
    result = await db.execute(stmt)
    loaded_profile = result.scalar_one_or_none()
    if not loaded_profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )
    return await evaluate_student_badges(loaded_profile)


@router.get(
    "/students/{id}",
    response_model=StudentBadgesResponse,
    summary="Get any student's badge collection",
)
async def get_student_badges(
    id: uuid.UUID,
    _=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve badges for any student by profile ID."""
    stmt = (
        select(StudentProfile)
        .where(StudentProfile.id == id)
        .options(
            selectinload(StudentProfile.projects),
            selectinload(StudentProfile.hackathons),
            selectinload(StudentProfile.certifications),
            selectinload(StudentProfile.publications),
        )
    )
    result = await db.execute(stmt)
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )
    return await evaluate_student_badges(profile)
