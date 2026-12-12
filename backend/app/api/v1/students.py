import logging
import uuid
from datetime import date, timedelta
from typing import Any, List, Optional, Type

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, HttpUrl
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_student
from app.core.database import get_db
from app.core.redis import enqueue_evaluation_job
from app.models.achievements import (
    AchievementClarification,
    Certification,
    Hackathon,
    Internship,
    LeadershipRole,
    MoocCourse,
    Project,
    Publication,
    VerificationStatus,
    Workshop,
)
from app.models.base import TimeStampedModel
from app.models.user import StudentProfile
from app.schemas.achievements import (
    AchievementClarificationCreate,
    AchievementClarificationResponse,
    CertificationCreate,
    CertificationResponse,
    HackathonCreate,
    HackathonResponse,
    InternshipCreate,
    InternshipProofUpdate,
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
from app.services.evaluators.github_crawler import GitHubCrawler
from app.services.scoring import (
    _normalize_company,
    _normalize_role,
    recalculate_student_score,
)

logger = logging.getLogger(__name__)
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
    logger.info(
        "Achievement deleted: student_id=%s type=%s achievement_id=%s",
        student_id,
        model_cls.__name__,
        item_id,
    )


def _validate_student_document_path(
    raw_path: Optional[str], student_id: uuid.UUID, field_name: str = "document_path"
) -> Optional[str]:
    """Ensure client-supplied document paths stay strictly inside the student's upload folder."""
    if raw_path is None:
        return None
    cleaned = raw_path.strip().replace("\\", "/")
    if not cleaned:
        return None
    expected_prefix = f"{student_id}/"
    parts = [p for p in cleaned.split("/") if p]
    if (
        cleaned.startswith("/")
        or ".." in parts
        or not cleaned.startswith(expected_prefix)
        or len(parts) != 2
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {field_name}: must reference a document uploaded by your account.",
        )
    return cleaned


async def _enqueue_or_record_failure(
    achievement: Any,
    job_payload: dict,
    db: AsyncSession,
) -> None:
    """Enqueue an evaluation job and surface queue outages instead of silently dropping it."""
    msg_id = await enqueue_evaluation_job(job_payload)
    if msg_id:
        return
    logger.error(
        "Failed to enqueue evaluation job for %s (%s): Redis stream unavailable.",
        job_payload.get("achievement_type"),
        job_payload.get("achievement_id"),
    )
    if hasattr(achievement, "verification_status"):
        achievement.verification_status = VerificationStatus.PENDING.value
    if hasattr(achievement, "ai_evaluation"):
        achievement.ai_evaluation = {
            "status": "QUEUE_ERROR",
            "error": {
                "error_type": "queue_unavailable",
                "message": "Background evaluation queue is temporarily unavailable.",
            },
            "justification": "Queued evaluation failed to dispatch to Redis Streams.",
        }
    await db.commit()


def _clean_achievement_data(payload: BaseModel, student_id: Optional[uuid.UUID] = None) -> dict:
    """Serialize Pydantic achievement payload converting HttpUrl instances to strings for SQL insertion."""
    data = payload.model_dump()
    for key, val in data.items():
        if isinstance(val, HttpUrl):
            data[key] = str(val)
    if student_id is not None:
        for path_field in ("document_path", "lor_document_path"):
            if path_field in data:
                data[path_field] = _validate_student_document_path(
                    data[path_field], student_id, path_field
                )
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
    logger.info(
        "Student profile updated: student_id=%s updated_fields=%s",
        current_profile.id,
        sorted(update_data.keys()),
    )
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
        **_clean_achievement_data(payload, current_profile.id),
    )
    db.add(cert)
    await db.commit()
    await db.refresh(cert)
    await _enqueue_or_record_failure(
        cert,
        {
            "achievement_type": "certification",
            "achievement_id": str(cert.id),
            "student_id": str(current_profile.id),
        },
        db,
    )
    await recalculate_student_score(current_profile.id, db)
    logger.info(
        "Certification added: student_id=%s certification_id=%s",
        current_profile.id,
        cert.id,
    )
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
@router.post(
    "/me/mooc-courses",
    response_model=MoocCourseResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
@router.post(
    "/me/mooc_courses",
    response_model=MoocCourseResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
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
    logger.info(
        "MOOC course added: student_id=%s mooc_id=%s",
        current_profile.id,
        course.id,
    )
    return course


@router.delete(
    "/me/moocs/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a MOOC course",
)
@router.delete(
    "/me/mooc-courses/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    include_in_schema=False,
)
@router.delete(
    "/me/mooc_courses/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    include_in_schema=False,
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
        **_clean_achievement_data(payload, current_profile.id),
    )
    db.add(hack)
    await db.commit()
    await db.refresh(hack)
    await _enqueue_or_record_failure(
        hack,
        {
            "achievement_type": "hackathon",
            "achievement_id": str(hack.id),
            "student_id": str(current_profile.id),
        },
        db,
    )
    await recalculate_student_score(current_profile.id, db)
    logger.info(
        "Hackathon added: student_id=%s hackathon_id=%s",
        current_profile.id,
        hack.id,
    )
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


def _canonical_repo_key(url: str | None) -> str | None:
    """Normalize a GitHub repository URL to lowercase 'owner/repo' (or stripped URL)."""
    if not url:
        return None
    parsed = GitHubCrawler.parse_repo_url(url)
    if parsed:
        return f"{parsed[0].lower()}/{parsed[1].lower()}"
    return url.strip().rstrip("/").lower()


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
    raw_url = payload.github_url or getattr(payload, "repo_url", None)
    candidate_key = _canonical_repo_key(str(raw_url) if raw_url else None)
    if candidate_key:
        existing_rows = (
            await db.execute(
                select(Project.github_url).where(
                    Project.student_id == current_profile.id
                )
            )
        ).scalars().all()
        for existing_gh in existing_rows:
            if candidate_key == _canonical_repo_key(existing_gh):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="This GitHub repository has already been added to your portfolio.",
                )

    proj = Project(
        student_id=current_profile.id,
        **_clean_achievement_data(payload, current_profile.id),
    )
    db.add(proj)
    await db.commit()
    await db.refresh(proj)
    await _enqueue_or_record_failure(
        proj,
        {
            "achievement_type": "project",
            "achievement_id": str(proj.id),
            "student_id": str(current_profile.id),
        },
        db,
    )
    await recalculate_student_score(current_profile.id, db)
    logger.info(
        "Project added: student_id=%s project_id=%s",
        current_profile.id,
        proj.id,
    )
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
        **_clean_achievement_data(payload, current_profile.id),
    )
    db.add(pub)
    await db.commit()
    await db.refresh(pub)
    await _enqueue_or_record_failure(
        pub,
        {
            "achievement_type": "publication",
            "achievement_id": str(pub.id),
            "student_id": str(current_profile.id),
        },
        db,
    )
    await recalculate_student_score(current_profile.id, db)
    logger.info(
        "Publication added: student_id=%s publication_id=%s",
        current_profile.id,
        pub.id,
    )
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


def _resolve_internship_window(
    start_date: Optional[date],
    end_date: Optional[date],
    duration_months: Optional[int],
) -> Optional[tuple[date, date]]:
    """Resolve an effective date window when at least one date bound is provided."""
    if start_date is None and end_date is None:
        return None
    duration_days = max(1, int(duration_months or 1)) * 30
    s = start_date if start_date is not None else end_date - timedelta(days=duration_days)
    e = end_date if end_date is not None else start_date + timedelta(days=duration_days)
    if e < s:
        s, e = e, s
    return s, e


def _is_overlapping_internship(
    existing: Internship,
    payload: InternshipCreate,
) -> bool:
    """Detect same-student duplicate or overlapping internships at the same company."""
    existing_company = _normalize_company(getattr(existing, "company", None))
    incoming_company = _normalize_company(payload.company)
    if not existing_company or existing_company != incoming_company:
        return False

    existing_window = _resolve_internship_window(
        getattr(existing, "start_date", None),
        getattr(existing, "end_date", None),
        getattr(existing, "duration_months", None),
    )
    incoming_window = _resolve_internship_window(
        payload.start_date,
        payload.end_date,
        payload.duration_months,
    )

    if existing_window is not None and incoming_window is not None:
        s1, e1 = existing_window
        s2, e2 = incoming_window
        return s1 <= e2 and s2 <= e1

    existing_role = _normalize_role(getattr(existing, "role", None))
    incoming_role = _normalize_role(payload.role)
    return bool(existing_role) and existing_role == incoming_role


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
    existing_rows = (
        await db.execute(
            select(Internship).where(Internship.student_id == current_profile.id)
        )
    ).scalars().all()
    for existing in existing_rows:
        if _is_overlapping_internship(existing, payload):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "An overlapping or duplicate internship entry for this company already "
                    "exists. Update your existing entry with completion proof or LOR instead."
                ),
            )

    intern = Internship(
        student_id=current_profile.id,
        **_clean_achievement_data(payload, current_profile.id),
    )
    db.add(intern)
    await db.commit()
    await db.refresh(intern)
    await _enqueue_or_record_failure(
        intern,
        {
            "achievement_type": "internship",
            "achievement_id": str(intern.id),
            "student_id": str(current_profile.id),
        },
        db,
    )
    await recalculate_student_score(current_profile.id, db)
    logger.info(
        "Internship added: student_id=%s internship_id=%s",
        current_profile.id,
        intern.id,
    )
    return intern


@router.patch(
    "/me/internships/{id}/proof",
    response_model=InternshipResponse,
    summary="Attach completion proof, LOR, or work summary to an existing internship",
)
async def update_internship_proof(
    id: uuid.UUID,
    payload: InternshipProofUpdate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Internship).where(
        Internship.id == id,
        Internship.student_id == current_profile.id,
    )
    res = await db.execute(stmt)
    internship = res.scalar_one_or_none()
    if not internship:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Internship not found or access denied",
        )

    update_data = payload.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one proof field must be provided to update.",
        )

    effective_start = update_data.get("start_date", internship.start_date)
    effective_end = update_data.get("end_date", internship.end_date)
    if effective_start and effective_end and effective_end < effective_start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="End date cannot be earlier than start date",
        )

    for path_field in ("document_path", "lor_document_path"):
        if path_field in update_data:
            update_data[path_field] = _validate_student_document_path(
                update_data[path_field], current_profile.id, path_field
            )

    for field, value in update_data.items():
        setattr(internship, field, value)

    internship.verification_status = VerificationStatus.PENDING.value
    await db.commit()
    await db.refresh(internship)
    await _enqueue_or_record_failure(
        internship,
        {
            "achievement_type": "internship",
            "achievement_id": str(internship.id),
            "student_id": str(current_profile.id),
        },
        db,
    )
    await recalculate_student_score(current_profile.id, db)
    logger.info(
        "Internship proof updated: student_id=%s internship_id=%s updated_fields=%s",
        current_profile.id,
        internship.id,
        sorted(update_data.keys()),
    )
    return internship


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
    logger.info(
        "Workshop added: student_id=%s workshop_id=%s",
        current_profile.id,
        wk.id,
    )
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
@router.post(
    "/me/leadership-roles",
    response_model=LeadershipRoleResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
@router.post(
    "/me/leadership_roles",
    response_model=LeadershipRoleResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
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
    logger.info(
        "Leadership role added: student_id=%s leadership_id=%s",
        current_profile.id,
        ldr.id,
    )
    return ldr


@router.delete(
    "/me/leadership/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a leadership role",
)
@router.delete(
    "/me/leadership-roles/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    include_in_schema=False,
)
@router.delete(
    "/me/leadership_roles/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    include_in_schema=False,
)
async def delete_leadership_role(
    id: uuid.UUID,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    await _delete_achievement(LeadershipRole, id, current_profile.id, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- 9. Achievement Clarifications & Two-Way Interrogation ---

ACHIEVEMENT_CATEGORY_MAP = {
    "certifications": (Certification, "certification"),
    "hackathons": (Hackathon, "hackathon"),
    "projects": (Project, "project"),
    "publications": (Publication, "publication"),
    "internships": (Internship, "internship"),
}


@router.get(
    "/me/{category}/{id}/clarifications",
    response_model=List[AchievementClarificationResponse],
    summary="Get clarification dialogue history for an achievement",
)
@router.get(
    "/me/{category}/{id}/clarification",
    response_model=List[AchievementClarificationResponse],
    include_in_schema=False,
)
async def get_achievement_clarifications(
    category: str,
    id: uuid.UUID,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    if category not in ACHIEVEMENT_CATEGORY_MAP:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category '{category}' does not support AI evaluations or clarifications",
        )
    model_cls, _ = ACHIEVEMENT_CATEGORY_MAP[category]
    stmt = select(model_cls).where(
        model_cls.id == id,
        model_cls.student_id == current_profile.id,
    )
    res = await db.execute(stmt)
    if not res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Achievement not found",
        )

    c_stmt = (
        select(AchievementClarification)
        .where(
            AchievementClarification.achievement_id == id,
            AchievementClarification.student_id == current_profile.id,
        )
        .order_by(AchievementClarification.created_at.asc())
    )
    c_res = await db.execute(c_stmt)
    return c_res.scalars().all()


@router.post(
    "/me/{category}/{id}/clarifications",
    response_model=AchievementClarificationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit student response to an AI clarification inquiry",
)
@router.post(
    "/me/{category}/{id}/clarification",
    response_model=AchievementClarificationResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def submit_achievement_clarification(
    category: str,
    id: uuid.UUID,
    payload: AchievementClarificationCreate,
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    if category not in ACHIEVEMENT_CATEGORY_MAP:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category '{category}' does not support AI evaluations or clarifications",
        )
    model_cls, ach_type = ACHIEVEMENT_CATEGORY_MAP[category]
    stmt = select(model_cls).where(
        model_cls.id == id,
        model_cls.student_id == current_profile.id,
    )
    res = await db.execute(stmt)
    achievement = res.scalar_one_or_none()
    if not achievement:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Achievement not found",
        )

    safe_supporting_doc = _validate_student_document_path(
        payload.supporting_document_path,
        current_profile.id,
        "supporting_document_path",
    )

    # If supporting document was uploaded, update the achievement's document_path if empty
    if safe_supporting_doc and not getattr(achievement, "document_path", None):
        if hasattr(achievement, "document_path"):
            achievement.document_path = safe_supporting_doc

    clarification = AchievementClarification(
        achievement_type=ach_type,
        achievement_id=id,
        student_id=current_profile.id,
        sender="STUDENT",
        message=payload.message.strip(),
        supporting_document_path=safe_supporting_doc,
        supporting_url=payload.supporting_url,
    )
    db.add(clarification)

    # Set status to PROCESSING and re-enqueue for AI re-evaluation
    achievement.verification_status = VerificationStatus.PROCESSING.value
    await db.commit()
    await db.refresh(clarification)

    await _enqueue_or_record_failure(
        achievement,
        {
            "achievement_type": ach_type,
            "achievement_id": str(id),
            "student_id": str(current_profile.id),
        },
        db,
    )

    logger.info(
        "Clarification submitted: student_id=%s category=%s achievement_id=%s clarification_id=%s",
        current_profile.id,
        ach_type,
        id,
        clarification.id,
    )
    return clarification
