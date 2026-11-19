import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.api.v1.students import _fetch_full_profile
from app.core.database import get_db
from app.core.redis import publish_leaderboard_event, zrem_student_all
from app.models.user import StudentProfile, User
from app.schemas.admin import PaginatedStudentsResponse, VerificationUpdate
from app.schemas.auth import StudentProfileBrief
from app.schemas.student import StudentProfileDetailResponse
from app.services.scoring import recalculate_student_score

router = APIRouter(
    prefix="/admin",
    tags=["Admin Student Management"],
    dependencies=[Depends(require_admin)],
)


@router.get(
    "/students",
    response_model=PaginatedStudentsResponse,
    summary="List, search, and filter all students with pagination (Admin only)",
)
async def list_students(
    page: Optional[int] = Query(None, ge=1, description="Page number (1-indexed)"),
    size: Optional[int] = Query(None, ge=1, le=500, description="Items per page"),
    skip: Optional[int] = Query(
        None, ge=0, description="Items to skip (0-indexed offset)"
    ),
    limit: Optional[int] = Query(None, ge=1, le=500, description="Max items to return"),
    program: Optional[str] = Query(
        None, description="Filter by academic program (e.g. BTech)"
    ),
    branch: Optional[str] = Query(None, description="Filter by branch (e.g. CSE)"),
    batch: Optional[int] = Query(
        None,
        ge=2000,
        le=2100,
        description="Filter by graduation passing year batch (e.g. 2028)",
    ),
    year: Optional[int] = Query(
        None, ge=1, le=6, description="Filter by academic year (legacy)"
    ),
    is_verified: Optional[bool] = Query(
        None, description="Filter by verification status"
    ),
    search: Optional[str] = Query(
        None, description="Search across student name or registration number"
    ),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve paginated student profiles with flexible multi-attribute filtering."""
    query = select(StudentProfile)
    count_query = select(func.count(StudentProfile.id))

    # Apply filters
    filters = []
    if program:
        filters.append(StudentProfile.program == program)
    if branch:
        filters.append(StudentProfile.branch == branch)
    if batch is not None:
        filters.append(StudentProfile.batch == batch)
    elif year is not None:
        # Backward-compatible year-to-batch mapping
        filters.append(StudentProfile.batch == (2028 - max(0, min(3, year - 1))))
    if is_verified is not None:
        filters.append(StudentProfile.is_verified == is_verified)
    if search:
        search_term = f"%{search.strip()}%"
        filters.append(
            or_(
                StudentProfile.name.ilike(search_term),
                StudentProfile.registration_number.ilike(search_term),
            )
        )

    if filters:
        query = query.where(*filters)
        count_query = count_query.where(*filters)

    # Total count
    total_result = await db.execute(count_query)
    total = total_result.scalar_one()

    # Interoperable pagination: support both (page, size) and (skip, limit)
    effective_size = limit if limit is not None else (size if size is not None else 10)
    if skip is not None:
        offset = skip
        effective_page = (skip // effective_size) + 1
    else:
        effective_page = page if page is not None else 1
        offset = (effective_page - 1) * effective_size

    # Stable, deterministic ordering by created_at DESC and id DESC to prevent pagination drift
    query = (
        query.order_by(StudentProfile.created_at.desc(), StudentProfile.id.desc())
        .offset(offset)
        .limit(effective_size)
    )

    result = await db.execute(query)
    students = result.scalars().all()

    return PaginatedStudentsResponse.create(
        items=[StudentProfileBrief.model_validate(s) for s in students],
        total=total,
        page=effective_page,
        size=effective_size,
        skip=offset,
        limit=effective_size,
    )


@router.get(
    "/students/{id}",
    response_model=StudentProfileDetailResponse,
    summary="Get full detailed record for any student (Admin only)",
)
async def get_student_details(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve full profile with all 8 achievements for admin review."""
    return await _fetch_full_profile(id, db)


@router.patch(
    "/students/{id}/verify",
    response_model=StudentProfileBrief,
    summary="Verify or unverify a student profile (Admin only)",
)
async def set_student_verification(
    id: uuid.UUID,
    payload: VerificationUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Toggle student verification status. Verified students become visible on the public leaderboard."""
    stmt = select(StudentProfile).where(StudentProfile.id == id)
    result = await db.execute(stmt)
    student = result.scalar_one_or_none()

    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )

    student.is_verified = payload.is_verified
    await db.commit()
    await db.refresh(student)

    # Re-sync score & rank in Redis Sorted Sets
    await recalculate_student_score(student.id, db)

    full_name = student.name or ""
    await publish_leaderboard_event(
        "STUDENT_VERIFIED" if payload.is_verified else "STUDENT_UNVERIFIED",
        {
            "student_id": str(student.id),
            "student_name": full_name,
            "registration_number": student.registration_number,
            "is_verified": payload.is_verified,
        },
    )

    return student


@router.delete(
    "/students/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a student account and all data (Admin only)",
)
async def delete_student(
    id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Permanently delete a student profile and their associated User account."""
    stmt = select(StudentProfile).where(StudentProfile.id == id)
    result = await db.execute(stmt)
    student = result.scalar_one_or_none()

    if not student:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )

    # Remove from Redis Sorted Sets
    await zrem_student_all(str(id))
    await publish_leaderboard_event(
        "STUDENT_REMOVED",
        {
            "student_id": str(id),
        },
    )

    # Deleting the parent User automatically cascades to StudentProfile and all 8 achievements
    user_stmt = select(User).where(User.id == student.user_id)
    user_result = await db.execute(user_stmt)
    user = user_result.scalar_one_or_none()

    if user:
        await db.delete(user)
    else:
        await db.delete(student)

    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
