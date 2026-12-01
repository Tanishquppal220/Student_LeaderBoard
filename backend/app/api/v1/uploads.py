import hashlib
import logging
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_student
from app.core.config import settings
from app.core.database import get_db
from app.models.achievements import Certification, Hackathon, Internship
from app.models.user import StudentProfile, User, UserRole
from app.schemas.achievements import DocumentUploadResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/uploads", tags=["Document Uploads"])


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

    # Plagiarism / duplicate detection across other students
    for model_cls in (Certification, Hackathon, Internship):
        stmt = (
            select(model_cls.id)
            .where(
                model_cls.document_hash == file_hash,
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
        "Document uploaded: student_id=%s path=%s mime=%s size_bytes=%d",
        current_profile.id,
        rel_path,
        content_type,
        len(content),
    )

    return DocumentUploadResponse(
        document_path=rel_path,
        document_hash=file_hash,
        mime_type=content_type,
        file_name=file.filename or saved_filename,
        size_bytes=len(content),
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
