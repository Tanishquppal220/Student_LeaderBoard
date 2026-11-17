from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_student
from app.core.database import get_db
from app.models.user import StudentProfile
from app.schemas.student import (
    StudentProfileDetailResponse,
    StudentProfileUpdate,
)

router = APIRouter(prefix="/students", tags=["Student Self-Service"])


async def _fetch_full_profile(profile_id, db: AsyncSession) -> StudentProfile:
    """Helper to fetch a student profile with all 8 achievement relationships eagerly loaded."""
    stmt = (
        select(StudentProfile)
        .options(
            selectinload(StudentProfile.certifications),
            selectinload(StudentProfile.mooc_courses),
            selectinload(StudentProfile.hackathons),
            selectinload(StudentProfile.projects),
            selectinload(StudentProfile.publications),
            selectinload(StudentProfile.internships),
            selectinload(StudentProfile.workshops),
            selectinload(StudentProfile.leadership_roles),
        )
        .where(StudentProfile.id == profile_id)
    )
    result = await db.execute(stmt)
    full_profile = result.scalar_one_or_none()
    if not full_profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )
    return full_profile


@router.get(
    "/me",
    response_model=StudentProfileDetailResponse,
    summary="Get authenticated student's full profile and achievements",
)
async def get_my_full_profile(
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve the full profile of the logged-in student including all achievements."""
    return await _fetch_full_profile(current_profile.id, db)


@router.put(
    "/me",
    response_model=StudentProfileDetailResponse,
    summary="Update authenticated student's profile details",
)
async def update_my_profile(
    payload: StudentProfileUpdate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """Update editable student profile fields (name, branch, year, CGPA, GitHub username)."""
    # Apply non-null updates
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(current_profile, field, value)

    await db.commit()
    return await _fetch_full_profile(current_profile.id, db)
