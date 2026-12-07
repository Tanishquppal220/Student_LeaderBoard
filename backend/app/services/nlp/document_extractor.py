import asyncio
import logging
import threading
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger(__name__)

MAX_OCR_PAGES = 3
MAX_NATIVE_PDF_PAGES = 20
OCR_DPI = 150
DEFAULT_MIN_OCR_CHARS = 40
MAX_EXTRACTED_PROMPT_CHARS = 4000

_ocr_lock = threading.Lock()
_cached_ocr_cls: Any = None
_cached_ocr_engine: Any = None


@dataclass
class ExtractedDocument:
    """Structured result from local document text extraction and OCR."""

    text: str
    method: str
    confidence: float
    page_count: int = 0
    char_count: int = 0
    page_images: list[bytes] = field(default_factory=list)
    error: Optional[str] = None

    def __post_init__(self) -> None:
        self.text = self.text or ""
        if self.char_count == 0 and self.text:
            self.char_count = len(self.text)
        self.confidence = max(0.0, min(1.0, float(self.confidence)))


def reset_ocr_engine() -> None:
    """Reset the cached RapidOCR engine instance (intended for tests)."""
    global _cached_ocr_cls, _cached_ocr_engine
    with _ocr_lock:
        _cached_ocr_cls = None
        _cached_ocr_engine = None


def _get_rapidocr_engine() -> Any:
    """Lazily initialize and cache the CPU RapidOCR engine."""
    global _cached_ocr_cls, _cached_ocr_engine
    from rapidocr_onnxruntime import RapidOCR

    with _ocr_lock:
        if _cached_ocr_engine is None or _cached_ocr_cls is not RapidOCR:
            _cached_ocr_engine = RapidOCR()
            _cached_ocr_cls = RapidOCR
        return _cached_ocr_engine


def _normalize_mime_type(mime_type: Optional[str]) -> str:
    normalized = (mime_type or "application/pdf").split(";")[0].strip().lower()
    return normalized or "application/pdf"


def _is_mostly_printable_text(text: str) -> bool:
    if not text:
        return False
    if "\x00" in text:
        return False
    printable_count = sum(1 for ch in text if ch.isprintable() or ch in "\r\n\t")
    return (printable_count / len(text)) >= 0.85


def _decode_mock_text(document_bytes: bytes, mime_type: str) -> str:
    """Return deterministic decoded UTF-8 text or a mock summary without loading OCR."""
    is_binary_pdf = document_bytes.startswith(b"%PDF") and (
        b"endobj" in document_bytes or b"stream" in document_bytes
    )
    if not is_binary_pdf:
        try:
            decoded = document_bytes.decode("utf-8")
            if _is_mostly_printable_text(decoded):
                return decoded.strip()
        except UnicodeDecodeError:
            pass
    return f"[Mock extracted {mime_type} text ({len(document_bytes)} bytes)]"


def _run_rapidocr_on_image(image_bytes: bytes) -> tuple[str, list[float]]:
    """Run RapidOCR on a single image buffer and return (text, confidence_scores)."""
    engine = _get_rapidocr_engine()
    result, _ = engine(image_bytes)
    if not result:
        return "", []

    lines: list[str] = []
    scores: list[float] = []
    for entry in result:
        if not isinstance(entry, (list, tuple)):
            continue
        if len(entry) >= 3:
            text_part = str(entry[1] or "").strip()
            score_raw = entry[2]
        elif len(entry) == 2:
            text_part = str(entry[0] or "").strip()
            score_raw = entry[1]
        else:
            continue

        if text_part:
            lines.append(text_part)
        try:
            score_val = float(score_raw)
            scores.append(max(0.0, min(1.0, score_val)))
        except (TypeError, ValueError):
            continue

    return "\n".join(lines), scores


def _mean_confidence(scores: list[float]) -> float:
    if not scores:
        return 0.0
    return round(sum(scores) / len(scores), 4)


def _extract_pdf_document(
    document_bytes: bytes,
    *,
    min_ocr_chars: int,
    include_page_images: bool,
    max_pages: int,
    dpi: int,
) -> ExtractedDocument:
    import pymupdf

    doc = None
    try:
        doc = pymupdf.open(stream=document_bytes, filetype="pdf")
        total_pages = len(doc)
        if total_pages == 0:
            return ExtractedDocument(
                text="",
                method="pymupdf_native",
                confidence=0.0,
                page_count=0,
                char_count=0,
                page_images=[],
            )

        native_limit = min(total_pages, MAX_NATIVE_PDF_PAGES)
        native_parts: list[str] = []
        for idx in range(native_limit):
            page_text = (doc[idx].get_text("text") or "").strip()
            if page_text:
                native_parts.append(page_text)
        native_text = "\n\n".join(native_parts).strip()

        needs_ocr = len(native_text) < min_ocr_chars
        page_images: list[bytes] = []
        if needs_ocr or include_page_images:
            render_limit = min(total_pages, max(1, max_pages))
            for idx in range(render_limit):
                pix = doc[idx].get_pixmap(dpi=dpi)
                page_images.append(pix.tobytes("png"))

        if not needs_ocr:
            return ExtractedDocument(
                text=native_text,
                method="pymupdf_native",
                confidence=1.0,
                page_count=total_pages,
                char_count=len(native_text),
                page_images=page_images if include_page_images else [],
            )

        ocr_parts: list[str] = []
        all_scores: list[float] = []
        for img_bytes in page_images:
            page_ocr_text, page_scores = _run_rapidocr_on_image(img_bytes)
            if page_ocr_text:
                ocr_parts.append(page_ocr_text)
            all_scores.extend(page_scores)

        ocr_text = "\n\n".join(ocr_parts).strip()
        if ocr_text:
            return ExtractedDocument(
                text=ocr_text,
                method="rapidocr_pdf",
                confidence=_mean_confidence(all_scores),
                page_count=total_pages,
                char_count=len(ocr_text),
                page_images=page_images,
            )

        if native_text:
            return ExtractedDocument(
                text=native_text,
                method="pymupdf_native",
                confidence=1.0,
                page_count=total_pages,
                char_count=len(native_text),
                page_images=page_images if include_page_images else [],
            )

        return ExtractedDocument(
            text="",
            method="rapidocr_pdf",
            confidence=0.0,
            page_count=total_pages,
            char_count=0,
            page_images=page_images,
        )
    except Exception as exc:
        logger.warning("Failed to extract PDF document content: %s", exc)
        return ExtractedDocument(
            text="",
            method="error",
            confidence=0.0,
            page_count=0,
            char_count=0,
            page_images=[],
            error=str(exc),
        )
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass


def extract_document_content(
    document_bytes: bytes,
    mime_type: str = "application/pdf",
    settings: Any = None,
    *,
    include_page_images: bool = False,
    max_pages: int = MAX_OCR_PAGES,
    dpi: int = OCR_DPI,
) -> ExtractedDocument:
    """
    Extract text (and optional rasterized PNG pages) from PDF or image bytes.

    Respects `NLP_BACKEND` ('mock' vs 'local'), `ENABLE_LOCAL_OCR`, and
    `NLP_MIN_OCR_CHARS` from `settings`.
    """
    if settings is None:
        from app.core.config import settings as default_settings

        settings = default_settings

    normalized_mime = _normalize_mime_type(mime_type)
    if not document_bytes:
        return ExtractedDocument(
            text="",
            method="empty",
            confidence=0.0,
            page_count=0,
            char_count=0,
            page_images=[],
        )

    nlp_backend = str(getattr(settings, "NLP_BACKEND", "local") or "local").strip().lower()
    if nlp_backend == "mock":
        mock_text = _decode_mock_text(document_bytes, normalized_mime)
        return ExtractedDocument(
            text=mock_text,
            method="mock",
            confidence=1.0,
            page_count=1,
            char_count=len(mock_text),
            page_images=[],
        )

    enable_local_ocr = bool(getattr(settings, "ENABLE_LOCAL_OCR", True))
    if not enable_local_ocr:
        return ExtractedDocument(
            text="",
            method="disabled",
            confidence=0.0,
            page_count=0,
            char_count=0,
            page_images=[],
        )

    min_ocr_chars = int(
        getattr(settings, "NLP_MIN_OCR_CHARS", DEFAULT_MIN_OCR_CHARS)
        or DEFAULT_MIN_OCR_CHARS
    )

    if normalized_mime == "application/pdf" or normalized_mime.endswith("/pdf"):
        return _extract_pdf_document(
            document_bytes,
            min_ocr_chars=min_ocr_chars,
            include_page_images=include_page_images,
            max_pages=max_pages,
            dpi=dpi,
        )

    if normalized_mime.startswith("image/"):
        try:
            ocr_text, scores = _run_rapidocr_on_image(document_bytes)
            return ExtractedDocument(
                text=ocr_text,
                method="rapidocr_image",
                confidence=_mean_confidence(scores),
                page_count=1,
                char_count=len(ocr_text),
                page_images=[document_bytes] if include_page_images else [],
            )
        except Exception as exc:
            logger.warning("Failed to run RapidOCR on image document: %s", exc)
            return ExtractedDocument(
                text="",
                method="error",
                confidence=0.0,
                page_count=0,
                char_count=0,
                page_images=[],
                error=str(exc),
            )

    if normalized_mime.startswith("text/"):
        decoded = document_bytes.decode("utf-8", errors="replace").strip()
        return ExtractedDocument(
            text=decoded,
            method="text_decode",
            confidence=1.0 if decoded else 0.0,
            page_count=1,
            char_count=len(decoded),
            page_images=[],
        )

    return ExtractedDocument(
        text="",
        method="unsupported",
        confidence=0.0,
        page_count=0,
        char_count=0,
        page_images=[],
    )


async def extract_document_content_async(
    document_bytes: bytes,
    mime_type: str = "application/pdf",
    settings: Any = None,
    *,
    include_page_images: bool = False,
    max_pages: int = MAX_OCR_PAGES,
    dpi: int = OCR_DPI,
) -> ExtractedDocument:
    """Run blocking PyMuPDF/RapidOCR document extraction in a worker thread."""
    return await asyncio.to_thread(
        extract_document_content,
        document_bytes,
        mime_type,
        settings,
        include_page_images=include_page_images,
        max_pages=max_pages,
        dpi=dpi,
    )


def build_ocr_prompt_and_metadata(
    extracted: ExtractedDocument,
    max_chars: int = MAX_EXTRACTED_PROMPT_CHARS,
) -> tuple[str, dict[str, Any]]:
    """Build bounded OCR prompt context and structured metadata for evaluators."""
    metadata: dict[str, Any] = {
        "ocr_char_count": extracted.char_count,
        "ocr_confidence": extracted.confidence,
        "ocr_method": extracted.method,
    }
    if not extracted.text:
        return "", metadata

    bounded_text = extracted.text[:max_chars]
    prompt_section = (
        f"\nExtracted Document OCR Text (method={extracted.method}, "
        f"confidence={extracted.confidence:.2f}):\n{bounded_text}\n"
    )
    return prompt_section, metadata
