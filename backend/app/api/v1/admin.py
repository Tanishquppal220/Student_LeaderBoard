import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_admin
from app.api.v1.students import _fetch_full_profile
from app.core.database import get_db
from app.core.redis import (
    enqueue_evaluation_job,
    list_failed_evaluation_jobs,
    publish_leaderboard_event,
    requeue_failed_evaluation_jobs,
    zrem_student_all,
)
from app.models.achievements import (
    AchievementClarification,
    Certification,
    Hackathon,
    Internship,
    Project,
    Publication,
    VerificationStatus,
)
from app.models.user import StudentProfile, User
from app.schemas.achievements import (
    AchievementClarificationResponse,
    TriageActionRequest,
    TriageItemResponse,
)
from app.schemas.admin import PaginatedStudentsResponse, VerificationUpdate
from app.schemas.auth import StudentProfileBrief
from app.schemas.student import StudentProfileDetailResponse
from app.services.scoring import recalculate_student_score

logger = logging.getLogger(__name__)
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
        filters.append(func.lower(StudentProfile.program) == program.strip().lower())
    if branch:
        filters.append(func.lower(StudentProfile.branch) == branch.strip().lower())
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

    logger.info(
        "Admin updated student verification: student_id=%s reg_no=%s is_verified=%s",
        student.id,
        student.registration_number,
        payload.is_verified,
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
        logger.warning("Admin delete student failed: student_id=%s not found", id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found",
        )

    reg_no = student.registration_number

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
    logger.warning(
        "Admin deleted student account: student_id=%s reg_no=%s",
        id,
        reg_no,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- AI Evaluation Triage Command Center ---

ADMIN_CATEGORY_MAP = {
    "certifications": (Certification, "certification"),
    "hackathons": (Hackathon, "hackathon"),
    "projects": (Project, "project"),
    "publications": (Publication, "publication"),
    "internships": (Internship, "internship"),
}


def _extract_achievement_title_and_details(
    category_key: str, item: Any
) -> tuple[str, Dict[str, Any]]:
    """Extract human-readable title and summary dict depending on achievement type."""
    if category_key == "certifications":
        title = item.title
        details = {
            "issuer": item.issuer,
            "issue_date": str(item.issue_date) if item.issue_date else None,
            "credential_url": item.credential_url,
        }
    elif category_key == "hackathons":
        title = item.name
        details = {
            "organizer": item.organizer,
            "year": item.year,
            "position": item.position,
            "prize_amount": item.prize_amount,
        }
    elif category_key == "projects":
        title = item.title
        details = {
            "description": item.description,
            "tech_stack": item.tech_stack,
            "github_url": item.github_url,
            "live_url": item.live_url,
        }
    elif category_key == "publications":
        title = item.title
        details = {
            "journal_or_conference": item.journal_or_conference,
            "year": item.year,
            "doi_url": item.doi_url,
        }
    elif category_key == "internships":
        title = f"{item.role} @ {item.company}"
        start_date = getattr(item, "start_date", None)
        end_date = getattr(item, "end_date", None)
        details = {
            "company": item.company,
            "role": item.role,
            "entry_type": getattr(item, "entry_type", "internship"),
            "proof_stage": getattr(item, "proof_stage", "offer_letter"),
            "start_date": str(start_date) if start_date else None,
            "end_date": str(end_date) if end_date else None,
            "duration_months": item.duration_months,
            "stipend_monthly": item.stipend_monthly,
            "ctc_annual": getattr(item, "ctc_annual", None),
            "work_summary": getattr(item, "work_summary", None),
            "lor_document_path": getattr(item, "lor_document_path", None),
        }
    else:
        title = "Achievement"
        details = {}
    return title, details


@router.get(
    "/triage/queue",
    response_model=List[TriageItemResponse],
    summary="List quarantined, flagged, and pending achievements for triage review (Admin only)",
)
async def get_triage_queue(
    status_filter: Optional[str] = Query(
        None,
        description="Filter status (e.g. FLAGGED_FOR_REVIEW, NEEDS_CLARIFICATION, PENDING, or all)",
    ),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve all submissions across all 5 evaluable domains requiring administrator inspection."""
    allowed_statuses = [
        VerificationStatus.FLAGGED_FOR_REVIEW.value,
        VerificationStatus.NEEDS_CLARIFICATION.value,
        VerificationStatus.PENDING.value,
    ]
    if status_filter and status_filter.upper() != "ALL":
        target_statuses = [status_filter.upper()]
    else:
        target_statuses = allowed_statuses

    raw_rows: List[tuple[str, str, Any, StudentProfile]] = []
    achievement_ids: List[uuid.UUID] = []

    for cat_key, (model_cls, ach_type) in ADMIN_CATEGORY_MAP.items():
        stmt = (
            select(model_cls, StudentProfile)
            .join(StudentProfile, model_cls.student_id == StudentProfile.id)
            .where(model_cls.verification_status.in_(target_statuses))
            .order_by(model_cls.created_at.desc())
        )
        res = await db.execute(stmt)
        for ach, student in res.all():
            raw_rows.append((cat_key, ach_type, ach, student))
            achievement_ids.append(ach.id)

    clarifications_by_ach: Dict[uuid.UUID, List[AchievementClarificationResponse]] = {}
    if achievement_ids:
        c_stmt = (
            select(AchievementClarification)
            .where(AchievementClarification.achievement_id.in_(achievement_ids))
            .order_by(AchievementClarification.created_at.asc())
        )
        c_res = await db.execute(c_stmt)
        for c in c_res.scalars().all():
            clarifications_by_ach.setdefault(c.achievement_id, []).append(
                AchievementClarificationResponse.model_validate(c)
            )

    all_triage_items: List[TriageItemResponse] = []
    for cat_key, ach_type, ach, student in raw_rows:
        title, details = _extract_achievement_title_and_details(cat_key, ach)
        all_triage_items.append(
            TriageItemResponse(
                id=ach.id,
                achievement_type=ach_type,
                student_id=student.id,
                student_name=student.name or "Unknown Student",
                registration_number=student.registration_number,
                title=title,
                details=details,
                verification_status=ach.verification_status,
                score_awarded=ach.score_awarded,
                confidence_score=ach.confidence_score,
                ai_evaluation=ach.ai_evaluation,
                document_path=getattr(ach, "document_path", None),
                clarifications=clarifications_by_ach.get(ach.id, []),
                created_at=ach.created_at,
            )
        )

    # Sort most recent submissions first
    all_triage_items.sort(key=lambda x: x.created_at, reverse=True)
    return all_triage_items


@router.post(
    "/triage/{category}/{id}/action",
    summary="Execute 1-click administrative triage action on an achievement (Admin only)",
)
async def triage_action(
    category: str,
    id: uuid.UUID,
    payload: TriageActionRequest,
    current_admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Approve, request additional student clarification, or reject an achievement submission.
    Recalculates student scores and broadcasts real-time WebSocket state changes.
    """
    cat_key = category.lower()
    if cat_key not in ADMIN_CATEGORY_MAP:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown achievement category '{category}'.",
        )

    model_cls, ach_type = ADMIN_CATEGORY_MAP[cat_key]
    stmt = select(model_cls).where(model_cls.id == id)
    res = await db.execute(stmt)
    achievement = res.scalar_one_or_none()

    if not achievement:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{ach_type.capitalize()} record not found.",
        )

    action_upper = payload.action.upper().strip()
    notes = payload.notes.strip() if payload.notes else None
    admin_id_tag = f"ADMIN_{current_admin.email}"

    if action_upper == "APPROVE":
        achievement.verification_status = VerificationStatus.VERIFIED.value
        score = (
            payload.score_override
            if payload.score_override is not None
            else (
                achievement.score_awarded
                if achievement.score_awarded is not None
                else 20.0
            )
        )
        achievement.score_awarded = score
        achievement.verified_by = admin_id_tag
        achievement.verified_at = datetime.now(timezone.utc)

        if notes:
            db.add(
                AchievementClarification(
                    achievement_type=ach_type,
                    achievement_id=id,
                    student_id=achievement.student_id,
                    sender="ADMIN",
                    message=f"Approved with admin notes: {notes}",
                )
            )

        await db.commit()
        await recalculate_student_score(achievement.student_id, db)

        await publish_leaderboard_event(
            "ACHIEVEMENT_EVALUATED",
            {
                "student_id": str(achievement.student_id),
                "achievement_type": ach_type,
                "achievement_id": str(id),
                "verification_status": VerificationStatus.VERIFIED.value,
                "score_awarded": score,
            },
        )
        logger.info(
            "Admin triage APPROVE: admin=%s category=%s achievement_id=%s student_id=%s score_awarded=%.2f",
            current_admin.email,
            ach_type,
            id,
            achievement.student_id,
            score,
        )
        return {
            "status": "success",
            "message": "Submission approved and score awarded.",
            "verification_status": VerificationStatus.VERIFIED.value,
            "score_awarded": score,
        }

    elif action_upper == "REQUEST_CLARIFICATION":
        achievement.verification_status = VerificationStatus.NEEDS_CLARIFICATION.value
        inquiry = (
            payload.clarification_prompt
            or notes
            or "Administrator requested additional verification proof or clarification."
        )

        db.add(
            AchievementClarification(
                achievement_type=ach_type,
                achievement_id=id,
                student_id=achievement.student_id,
                sender="ADMIN",
                message=inquiry,
            )
        )

        await db.commit()
        await recalculate_student_score(achievement.student_id, db)

        await publish_leaderboard_event(
            "ACHIEVEMENT_EVALUATED",
            {
                "student_id": str(achievement.student_id),
                "achievement_type": ach_type,
                "achievement_id": str(id),
                "verification_status": VerificationStatus.NEEDS_CLARIFICATION.value,
            },
        )
        logger.info(
            "Admin triage REQUEST_CLARIFICATION: admin=%s category=%s achievement_id=%s student_id=%s",
            current_admin.email,
            ach_type,
            id,
            achievement.student_id,
        )
        return {
            "status": "success",
            "message": "Clarification request sent to student.",
            "verification_status": VerificationStatus.NEEDS_CLARIFICATION.value,
        }

    elif action_upper == "REJECT":
        achievement.verification_status = VerificationStatus.REJECTED.value
        achievement.score_awarded = 0.0
        achievement.verified_by = admin_id_tag
        achievement.verified_at = datetime.now(timezone.utc)

        if notes:
            db.add(
                AchievementClarification(
                    achievement_type=ach_type,
                    achievement_id=id,
                    student_id=achievement.student_id,
                    sender="ADMIN",
                    message=f"Rejected: {notes}",
                )
            )

        await db.commit()
        await recalculate_student_score(achievement.student_id, db)

        await publish_leaderboard_event(
            "ACHIEVEMENT_EVALUATED",
            {
                "student_id": str(achievement.student_id),
                "achievement_type": ach_type,
                "achievement_id": str(id),
                "verification_status": VerificationStatus.REJECTED.value,
                "score_awarded": 0.0,
            },
        )
        logger.info(
            "Admin triage REJECT: admin=%s category=%s achievement_id=%s student_id=%s",
            current_admin.email,
            ach_type,
            id,
            achievement.student_id,
        )
        return {
            "status": "success",
            "message": "Submission rejected.",
            "verification_status": VerificationStatus.REJECTED.value,
            "score_awarded": 0.0,
        }

    else:
        logger.warning(
            "Invalid admin triage action '%s' by admin=%s for category=%s achievement_id=%s",
            payload.action,
            current_admin.email,
            ach_type,
            id,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid triage action '{payload.action}'. Expected APPROVE, REQUEST_CLARIFICATION, or REJECT.",
        )


async def _collect_queue_error_achievements(
    db: AsyncSession, limit: int
) -> list[tuple[str, Any]]:
    """Return PENDING achievements whose enqueue failed (ai_evaluation.status == QUEUE_ERROR)."""
    matches: list[tuple[str, Any]] = []
    for model_cls, ach_type in ADMIN_CATEGORY_MAP.values():
        remaining = limit - len(matches)
        if remaining <= 0:
            break
        stmt = (
            select(model_cls)
            .where(
                model_cls.verification_status == VerificationStatus.PENDING.value,
                model_cls.ai_evaluation["status"].as_string() == "QUEUE_ERROR",
            )
            .limit(remaining)
        )
        rows = (await db.execute(stmt)).scalars().all()
        matches.extend((ach_type, row) for row in rows)
    return matches


@router.get(
    "/evaluations/failed",
    summary="List failed AI evaluation jobs awaiting replay (Admin only)",
)
async def get_failed_evaluations(
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    """Return jobs moved to the dead-letter stream or stranded by Redis queue outages."""
    jobs = await list_failed_evaluation_jobs(count=limit)
    seen_ids = {str(j.get("achievement_id")) for j in jobs if j.get("achievement_id")}
    queue_errors = await _collect_queue_error_achievements(db, limit)
    for ach_type, rec in queue_errors:
        if len(jobs) >= limit:
            break
        ach_id = str(rec.id)
        if ach_id in seen_ids:
            continue
        seen_ids.add(ach_id)
        ai_eval = rec.ai_evaluation if isinstance(rec.ai_evaluation, dict) else {}
        jobs.append(
            {
                "failed_msg_id": f"queue-error:{ach_type}:{ach_id}",
                "achievement_type": ach_type,
                "achievement_id": ach_id,
                "student_id": str(rec.student_id),
                "failed_at": rec.updated_at.isoformat() if rec.updated_at else None,
                "error": ai_eval.get("error"),
            }
        )
    return {"count": len(jobs), "items": jobs}


@router.post(
    "/evaluations/retry-failed",
    summary="Replay failed AI evaluation jobs back onto the evaluation queue (Admin only)",
)
async def retry_failed_evaluations(
    limit: int = Query(100, ge=1, le=500),
    current_admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Reset failed and QUEUE_ERROR jobs in DB first, then enqueue them onto stream:evaluations."""
    failed_jobs = await list_failed_evaluation_jobs(count=limit)
    queue_error_rows = await _collect_queue_error_achievements(db, limit)
    if not failed_jobs and not queue_error_rows:
        return {"requeued_count": 0, "items": []}

    type_to_model = {ach_type: model_cls for model_cls, ach_type in ADMIN_CATEGORY_MAP.values()}
    allowed_msg_ids: set[str] = set()
    redis_ach_ids: set[str] = set()

    for job in failed_jobs:
        msg_id = str(job.get("failed_msg_id") or "")
        if msg_id:
            allowed_msg_ids.add(msg_id)
        ach_type = str(job.get("achievement_type", "")).lower().strip()
        ach_id_raw = job.get("achievement_id")
        if ach_id_raw:
            redis_ach_ids.add(str(ach_id_raw))
        model_cls = type_to_model.get(ach_type)
        if not model_cls or not ach_id_raw:
            continue
        try:
            ach_uuid = uuid.UUID(str(ach_id_raw))
        except ValueError:
            continue
        rec = (
            await db.execute(select(model_cls).where(model_cls.id == ach_uuid))
        ).scalar_one_or_none()
        if rec is not None:
            rec.verification_status = VerificationStatus.PENDING.value
            rec.ai_evaluation = {"status": "REQUEUED_BY_ADMIN"}

    pending_queue_error_jobs: list[tuple[Any, dict[str, str]]] = []
    for ach_type, rec in queue_error_rows:
        if str(rec.id) in redis_ach_ids:
            continue
        rec.verification_status = VerificationStatus.PENDING.value
        rec.ai_evaluation = {"status": "REQUEUED_BY_ADMIN"}
        pending_queue_error_jobs.append(
            (
                rec,
                {
                    "achievement_type": ach_type,
                    "achievement_id": str(rec.id),
                    "student_id": str(rec.student_id),
                },
            )
        )

    # Commit DB status reset before pushing onto Redis so workers never race ahead of commit
    await db.commit()
    requeued = (
        await requeue_failed_evaluation_jobs(
            count=limit,
            allowed_msg_ids=allowed_msg_ids,
        )
        if failed_jobs
        else []
    )
    for rec, clean_job in pending_queue_error_jobs:
        new_id = await enqueue_evaluation_job(clean_job)
        if new_id:
            requeued.append({"new_msg_id": new_id, **clean_job})
        else:
            rec.ai_evaluation = {
                "status": "QUEUE_ERROR",
                "error": {
                    "error_type": "queue_unavailable",
                    "message": "Background evaluation queue is temporarily unavailable.",
                },
                "justification": "Queued evaluation failed to dispatch to Redis Streams.",
            }
            await db.commit()
    logger.info(
        "Admin %s replayed %d failed evaluation jobs onto the queue.",
        current_admin.email,
        len(requeued),
    )
    return {"requeued_count": len(requeued), "items": requeued}
