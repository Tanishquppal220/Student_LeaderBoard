import uuid
from typing import Type

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, HttpUrl
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_student
from app.core.database import get_db
from app.core.redis import enqueue_evaluation_job
from app.models.achievements import (
    Certification,
    Hackathon,
    Internship,
    LeadershipRole,
    MoocCourse,
    Project,
    Publication,
    Workshop,
)
from app.models.base import TimeStampedModel
from app.models.user import StudentProfile
from app.schemas.achievements import (
    CertificationCreate,
    CertificationResponse,
    HackathonCreate,
    HackathonResponse,
    InternshipCreate,
    InternshipResponse,
    LeadershipRoleCreate,
    LeadershipRoleResponse,
    MoocCourseCreate,
    MoocCourseResponse,
    ProjectCreate,
    ProjectResponse,
    PublicationCreate,
    PublicationResponse,
    WorkshopCreate,
    WorkshopResponse,
)
from app.schemas.student import (
    StudentProfileDetailResponse,
    StudentProfileUpdate,
)
from app.services.scoring import recalculate_student_score

router = APIRouter(prefix="/students", tags=["Student Self-Service"])


async def _fetch_full_profile(
    profile_id: uuid.UUID, db: AsyncSession
) -> StudentProfile:
    """Fetch a student profile with all 8 achievement relationships eagerly loaded."""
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
            selectinload(StudentProfile.connected_accounts),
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


async def _delete_achievement(
    model_cls: Type[TimeStampedModel],
    item_id: uuid.UUID,
    student_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    """Helper to delete an achievement record ensuring it belongs to the authenticated student."""
    stmt = select(model_cls).where(
        model_cls.id == item_id,
        model_cls.student_id == student_id,  # Strict tenant/user isolation
    )
    result = await db.execute(stmt)
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{model_cls.__name__} not found or access denied",
        )
    await db.delete(item)
    await db.commit()
    await recalculate_student_score(student_id, db)


def _clean_achievement_data(payload: BaseModel) -> dict:
    """Serialize Pydantic achievement payload converting HttpUrl instances to strings for SQL insertion."""
    data = payload.model_dump()
    for key, val in data.items():
        if isinstance(val, HttpUrl):
            data[key] = str(val)
    return data


# --- Profile Root Endpoints ---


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
    """Update editable student profile fields (name, program, branch, batch, CGPA, GitHub username)."""
    update_data = payload.model_dump(exclude_unset=True)
    if "year" in update_data and "batch" not in update_data:
        y = update_data.pop("year")
        if y is not None:
            update_data["batch"] = 2028 - max(0, min(3, y - 1))
    elif "year" in update_data:
        update_data.pop("year")

    for field, value in update_data.items():
        setattr(current_profile, field, value)

    await db.commit()
    await recalculate_student_score(current_profile.id, db)
    return await _fetch_full_profile(current_profile.id, db)


# --- 1. Certifications ---


@router.post(
    "/me/certifications",
    response_model=CertificationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a certification",
)
async def add_certification(
    payload: CertificationCreate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    cert = Certification(
        student_id=current_profile.id,
        **_clean_achievement_data(payload),
    )
    db.add(cert)
    await db.commit()
    await db.refresh(cert)
    await enqueue_evaluation_job(
        {
            "achievement_type": "certification",
            "achievement_id": str(cert.id),
            "student_id": str(current_profile.id),
        }
    )
    await recalculate_student_score(current_profile.id, db)
    return cert


@router.delete(
    "/me/certifications/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a certification",
)
async def delete_certification(
    id: uuid.UUID,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    await _delete_achievement(Certification, id, current_profile.id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 2. MOOC Courses ---


@router.post(
    "/me/moocs",
    response_model=MoocCourseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a completed MOOC course",
)
async def add_mooc_course(
    payload: MoocCourseCreate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    course = MoocCourse(
        student_id=current_profile.id,
        **_clean_achievement_data(payload),
    )
    db.add(course)
    await db.commit()
    await db.refresh(course)
    await recalculate_student_score(current_profile.id, db)
    return course


@router.delete(
    "/me/moocs/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a MOOC course",
)
async def delete_mooc_course(
    id: uuid.UUID,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    await _delete_achievement(MoocCourse, id, current_profile.id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 3. Hackathons ---


@router.post(
    "/me/hackathons",
    response_model=HackathonResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a hackathon participation or award",
)
async def add_hackathon(
    payload: HackathonCreate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    hack = Hackathon(
        student_id=current_profile.id,
        **_clean_achievement_data(payload),
    )
    db.add(hack)
    await db.commit()
    await db.refresh(hack)
    await enqueue_evaluation_job(
        {
            "achievement_type": "hackathon",
            "achievement_id": str(hack.id),
            "student_id": str(current_profile.id),
        }
    )
    await recalculate_student_score(current_profile.id, db)
    return hack


@router.delete(
    "/me/hackathons/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a hackathon entry",
)
async def delete_hackathon(
    id: uuid.UUID,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    await _delete_achievement(Hackathon, id, current_profile.id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 4. Projects ---


@router.post(
    "/me/projects",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a technical project",
)
async def add_project(
    payload: ProjectCreate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    proj = Project(
        student_id=current_profile.id,
        **_clean_achievement_data(payload),
    )
    db.add(proj)
    await db.commit()
    await db.refresh(proj)
    await enqueue_evaluation_job(
        {
            "achievement_type": "project",
            "achievement_id": str(proj.id),
            "student_id": str(current_profile.id),
        }
    )
    await recalculate_student_score(current_profile.id, db)
    return proj


@router.delete(
    "/me/projects/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a project",
)
async def delete_project(
    id: uuid.UUID,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    await _delete_achievement(Project, id, current_profile.id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 5. Publications ---


@router.post(
    "/me/publications",
    response_model=PublicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a research publication",
)
async def add_publication(
    payload: PublicationCreate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    pub = Publication(
        student_id=current_profile.id,
        **_clean_achievement_data(payload),
    )
    db.add(pub)
    await db.commit()
    await db.refresh(pub)
    await enqueue_evaluation_job(
        {
            "achievement_type": "publication",
            "achievement_id": str(pub.id),
            "student_id": str(current_profile.id),
        }
    )
    await recalculate_student_score(current_profile.id, db)
    return pub


@router.delete(
    "/me/publications/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a publication",
)
async def delete_publication(
    id: uuid.UUID,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    await _delete_achievement(Publication, id, current_profile.id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 6. Internships ---


@router.post(
    "/me/internships",
    response_model=InternshipResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an internship experience",
)
async def add_internship(
    payload: InternshipCreate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    intern = Internship(
        student_id=current_profile.id,
        **_clean_achievement_data(payload),
    )
    db.add(intern)
    await db.commit()
    await db.refresh(intern)
    await enqueue_evaluation_job(
        {
            "achievement_type": "internship",
            "achievement_id": str(intern.id),
            "student_id": str(current_profile.id),
        }
    )
    await recalculate_student_score(current_profile.id, db)
    return intern


@router.delete(
    "/me/internships/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an internship",
)
async def delete_internship(
    id: uuid.UUID,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    await _delete_achievement(Internship, id, current_profile.id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 7. Workshops ---


@router.post(
    "/me/workshops",
    response_model=WorkshopResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a workshop attendance or presentation",
)
async def add_workshop(
    payload: WorkshopCreate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    wk = Workshop(
        student_id=current_profile.id,
        **_clean_achievement_data(payload),
    )
    db.add(wk)
    await db.commit()
    await db.refresh(wk)
    await recalculate_student_score(current_profile.id, db)
    return wk


@router.delete(
    "/me/workshops/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a workshop",
)
async def delete_workshop(
    id: uuid.UUID,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    await _delete_achievement(Workshop, id, current_profile.id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 8. Leadership Roles ---


@router.post(
    "/me/leadership",
    response_model=LeadershipRoleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a leadership or club role",
)
async def add_leadership_role(
    payload: LeadershipRoleCreate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    ldr = LeadershipRole(
        student_id=current_profile.id,
        **_clean_achievement_data(payload),
    )
    db.add(ldr)
    await db.commit()
    await db.refresh(ldr)
    await recalculate_student_score(current_profile.id, db)
    return ldr


@router.delete(
    "/me/leadership/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a leadership role",
)
async def delete_leadership_role(
    id: uuid.UUID,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    await _delete_achievement(LeadershipRole, id, current_profile.id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
