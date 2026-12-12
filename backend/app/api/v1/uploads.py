import hashlib
import logging
import uuid
from pathlib import Path
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_student
from app.core.config import settings
from app.core.database import get_db
from app.models.achievements import Certification, Hackathon, Internship
from app.models.user import StudentProfile, User, UserRole
from app.schemas.achievements import DocumentUploadResponse
from app.services.nlp.document_extractor import extract_document_content_async
from app.services.nlp.document_forensics import analyze_document_forensics_async
from app.services.nlp.text_similarity import find_near_duplicates

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/uploads", tags=["Document Uploads"])

MIN_SUBSTANTIAL_TEXT_CHARS = 60
NEAR_DUPLICATE_THRESHOLD = 0.88


NEAR_DUPLICATE_SCAN_LIMIT = 500


def _extract_row_texts(
    model_name: str,
    record_id: Any,
    ai_eval: Any,
    primary_text: Any,
) -> list[tuple[str, str]]:
    """Collect candidate text snippets from lightweight row columns for near-duplicate checks."""
    candidates: list[tuple[str, str]] = []
    seen_texts: set[str] = set()

    def _add(field_name: str, raw_val: Any) -> None:
        if not isinstance(raw_val, str):
            return
        cleaned = raw_val.strip()
        if cleaned and cleaned not in seen_texts:
            seen_texts.add(cleaned)
            candidates.append((f"{model_name}:{record_id}:{field_name}", cleaned))

    if isinstance(ai_eval, dict):
        _add("ai_ocr_text_preview", ai_eval.get("ocr_text_preview"))
        _add("ai_extracted_text", ai_eval.get("extracted_text"))
        extracted_meta = ai_eval.get("extracted_metadata")
        if isinstance(extracted_meta, dict):
            _add("meta_ocr_text_preview", extracted_meta.get("ocr_text_preview"))
            _add("meta_extracted_text", extracted_meta.get("extracted_text"))

    _add("primary_text", primary_text)
    return candidates


async def _find_cross_student_near_duplicate(
    extracted_text: str,
    student_id: uuid.UUID,
    db: AsyncSession,
) -> dict[str, Any] | None:
    """Check extracted document text against other students' stored proof text."""
    # shortcut: in-memory similarity scan bounded to 500 most recent rows per table; move to pg_trgm/pgvector index if proofs exceed ~5k rows.
    corpus_items: list[tuple[str, str]] = []
    specs = (
        (Certification, Certification.title),
        (Hackathon, Hackathon.name),
        (Internship, Internship.work_summary),
    )
    for model_cls, text_col in specs:
        stmt = (
            select(model_cls.id, model_cls.ai_evaluation, text_col)
            .where(model_cls.student_id != student_id)
            .order_by(model_cls.created_at.desc())
            .limit(NEAR_DUPLICATE_SCAN_LIMIT)
        )
        res = await db.execute(stmt)
        for rec_id, ai_eval, primary_text in res.all():
            corpus_items.extend(
                _extract_row_texts(model_cls.__name__, rec_id, ai_eval, primary_text)
            )

    if not corpus_items:
        return None

    matches = find_near_duplicates(
        extracted_text,
        corpus_items,
        threshold=NEAR_DUPLICATE_THRESHOLD,
    )
    return matches[0] if matches else None


@router.post(
    "/document",
    response_model=DocumentUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload achievement proof document (PDF or Image)",
)
async def upload_document(
    file: UploadFile = File(...),
    current_profile: StudentProfile = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    """
    Ingests and securely stores student achievement proof documents.
    Validates MIME type, maximum 10MB file size, and detects plagiarism via SHA-256 cross-student deduplication.
    """
    content_type = file.content_type or ""
    if content_type not in settings.ALLOWED_UPLOAD_MIME_TYPES:
        logger.warning(
            "Document upload rejected (unsupported MIME): student_id=%s mime=%s",
            current_profile.id,
            content_type,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"File type '{content_type}' is not supported. "
                f"Allowed types: {', '.join(settings.ALLOWED_UPLOAD_MIME_TYPES)}"
            ),
        )

    content = await file.read()
    if len(content) == 0:
        logger.warning(
            "Document upload rejected (empty file): student_id=%s",
            current_profile.id,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(content) > settings.MAX_UPLOAD_SIZE_BYTES:
        max_mb = settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)
        logger.warning(
            "Document upload rejected (oversized %d bytes): student_id=%s",
            len(content),
            current_profile.id,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File size exceeds maximum allowed limit of {max_mb}MB.",
        )

    file_hash = hashlib.sha256(content).hexdigest()

    # Plagiarism / duplicate detection across other students (exact SHA-256)
    for model_cls in (Certification, Hackathon, Internship):
        hash_filter = (
            or_(
                model_cls.document_hash == file_hash,
                model_cls.lor_document_hash == file_hash,
            )
            if model_cls is Internship
            else model_cls.document_hash == file_hash
        )
        stmt = (
            select(model_cls.id)
            .where(
                hash_filter,
                model_cls.student_id != current_profile.id,
            )
            .limit(1)
        )
        res = await db.execute(stmt)
        if res.scalar_one_or_none():
            logger.warning(
                "Duplicate document detected across students: student_id=%s sha256=%s",
                current_profile.id,
                file_hash,
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate document detected. This proof has already been submitted by another student.",
            )

    # Local OCR/text extraction and cross-student near-duplicate detection
    extracted_doc = await extract_document_content_async(
        content,
        content_type,
        settings,
    )
    extracted_text = (extracted_doc.text or "").strip()
    if len(extracted_text) >= MIN_SUBSTANTIAL_TEXT_CHARS:
        near_match = await _find_cross_student_near_duplicate(
            extracted_text,
            current_profile.id,
            db,
        )
        if near_match is not None:
            logger.warning(
                "Near-duplicate document detected across students: student_id=%s match_id=%s score=%.4f",
                current_profile.id,
                near_match["id"],
                near_match["combined_score"],
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Duplicate document detected. Similar proof content has already "
                    "been submitted by another student."
                ),
            )

    # Local document tampering & forensic inspection
    forensic_report = await analyze_document_forensics_async(
        content,
        content_type,
        settings,
    )

    # Determine safe file extension
    ext = Path(file.filename or "").suffix.lower()
    if ext not in [".pdf", ".png", ".jpg", ".jpeg"]:
        mime_map = {
            "application/pdf": ".pdf",
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
        }
        ext = mime_map.get(content_type, ".pdf")

    student_dir = settings.UPLOAD_DIR / str(current_profile.id)
    student_dir.mkdir(parents=True, exist_ok=True)

    saved_filename = f"{uuid.uuid4().hex}{ext}"
    dest_path = student_dir / saved_filename
    dest_path.write_bytes(content)

    rel_path = f"{current_profile.id}/{saved_filename}"
    logger.info(
        "Document uploaded: student_id=%s path=%s mime=%s size_bytes=%d tamper_risk=%.4f",
        current_profile.id,
        rel_path,
        content_type,
        len(content),
        forensic_report.tamper_risk_score,
    )

    return DocumentUploadResponse(
        document_path=rel_path,
        document_hash=file_hash,
        mime_type=content_type,
        file_name=file.filename or saved_filename,
        size_bytes=len(content),
        tamper_risk_score=forensic_report.tamper_risk_score,
        forensic_flags=list(forensic_report.forensic_flags),
        extracted_urls=list(forensic_report.extracted_urls),
    )


@router.get(
    "/document/{student_id}/{filename}",
    response_class=FileResponse,
    summary="Download or view an uploaded document",
)
async def get_uploaded_document(
    student_id: uuid.UUID,
    filename: str,
    current_user: User = Depends(get_current_user),
):
    """
    Secure retrieval of uploaded documents with tenant isolation.
    Only the student owner or an institutional admin may view the document.
    """
    is_admin = current_user.role == UserRole.ADMIN
    is_owner = (
        current_user.student_profile is not None
        and current_user.student_profile.id == student_id
    )

    if not (is_admin or is_owner):
        logger.warning(
            "Forbidden document access attempt: user_id=%s target_student_id=%s filename=%s",
            current_user.id,
            student_id,
            filename,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: you do not have permission to view this document.",
        )

    safe_filename = Path(filename).name
    file_path = (settings.UPLOAD_DIR / str(student_id) / safe_filename).resolve()

    # Prevent directory traversal attacks
    upload_dir_resolved = settings.UPLOAD_DIR.resolve()
    try:
        file_path.relative_to(upload_dir_resolved)
    except ValueError:
        logger.warning(
            "Invalid document path traversal attempt: user_id=%s student_id=%s filename=%s",
            current_user.id,
            student_id,
            filename,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path.",
        )

    if not file_path.is_file():
        logger.warning(
            "Requested document not found: student_id=%s filename=%s",
            student_id,
            safe_filename,
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested document was not found.",
        )

    return FileResponse(path=str(file_path))
