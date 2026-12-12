"""Local document & image forensics engine (zero-LLM, CPU-only).

Performs deterministic forensic checks on uploaded PDFs and images using
already-installed libraries (PyMuPDF, Pillow, NumPy, OpenCV) prior to Vision LLM
evaluation:
- PDF metadata & incremental revision inspection
- Layout font-span consistency & opaque whiteout rectangle overlap detection
- PDF hyperlink & QR code payload extraction
- Image EXIF/Software inspection, JPEG Error Level Analysis (ELA), and local
  Laplacian sharpness variance outlier detection
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import math
import re
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Optional

import numpy as np
from PIL import ExifTags, Image

logger = logging.getLogger(__name__)

_CV2_UNSET = object()
_cv2_lock = threading.Lock()
_cv2_module: Any = _CV2_UNSET


def _get_cv2() -> Any:
    """Lazily import OpenCV so missing system libs (e.g. libGL.so.1) never crash app startup."""
    global _cv2_module
    if _cv2_module is not _CV2_UNSET:
        return _cv2_module
    with _cv2_lock:
        if _cv2_module is not _CV2_UNSET:
            return _cv2_module
        try:
            import cv2  # type: ignore[import-not-found]

            _cv2_module = cv2
        except (ImportError, OSError) as exc:
            logger.warning(
                "OpenCV (cv2) unavailable (%s); falling back to NumPy forensics without QR decoding.",
                exc,
            )
            _cv2_module = None
        return _cv2_module

MAX_PDF_SCAN_PAGES = 20
MAX_QR_RASTER_PAGES = 3
QR_RASTER_DPI = 150
MOCK_TAMPER_RISK_SCORE = 0.05

SUSPICIOUS_PDF_EDITORS: tuple[str, ...] = (
    "canva",
    "photoshop",
    "gimp",
    "ilovepdf",
    "smallpdf",
    "sejda",
    "pdf24",
    "foxit phantom",
    "wps",
)

SUSPICIOUS_IMAGE_EDITORS: tuple[str, ...] = SUSPICIOUS_PDF_EDITORS + (
    "paint.net",
    "pixlr",
    "picsart",
    "snapseed",
    "affinity",
    "lightroom",
)

MIN_MOD_CREATION_DELTA_HOURS = 24.0
LARGE_MOD_CREATION_DELTA_DAYS = 7.0
MIN_FONT_SIZE_DIFF_PT = 1.5
MIN_FONT_SIZE_REL_DIFF = 0.12

_URL_RE = re.compile(r"https?://[^\s)\]>\"'<]+", re.IGNORECASE)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SUBSET_PREFIX_RE = re.compile(r"^[A-Z]{6}\+")
_FONT_STYLE_SUFFIX_RE = re.compile(
    r"[-,_ ]?(?:bolditalic|boldoblique|semibold|demibold|extrabold|ultrabold|"
    r"bold|italic|oblique|regular|medium|light|thin|black|heavy|condensed|"
    r"narrow|book|roman|psmt|mt|ps)+$",
    re.IGNORECASE,
)
_PDF_DATE_RE = re.compile(
    r"^(?:D:)?"
    r"(?P<year>\d{4})"
    r"(?P<month>\d{2})?"
    r"(?P<day>\d{2})?"
    r"(?P<hour>\d{2})?"
    r"(?P<minute>\d{2})?"
    r"(?P<second>\d{2})?"
    r"(?P<tz>Z|[+-]\d{2}'?\d{2}'?|[+-]\d{2}:\d{2}|[+-]\d{2})?"
)
_SENSITIVE_LINE_RE = re.compile(
    r"\b(?:"
    r"name|awarded|certify|certificate|student|intern|candidate|recipient|"
    r"date|issued|valid|duration|from|to|stipend|salary|ctc|compensation|"
    r"remuneration|pay|package|inr|rs|usd|lpa|id|roll|reg(?:istration)?|"
    r"ref(?:erence)?|offer|role|designation"
    r")\b"
    r"|(?:₹|\$|€|£)\s*\d[\d,]*"
    r"|\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"
    r"|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\s+\d{1,2},?\s+\d{4}\b"
    r"|\b[A-Z]{2,}[-/]?\d{3,}\b",
    re.IGNORECASE,
)
_SUPERSCRIPT_TOKENS = frozenset({"st", "nd", "rd", "th", "*", "†", "‡", "®", "™", "©"})

FORENSIC_FEATURE_NAMES: tuple[str, ...] = (
    "is_pdf",
    "is_image",
    "log_byte_size",
    "suspicious_editor",
    "page_count",
    "eof_count",
    "prev_count",
    "has_digital_signature",
    "incremental_revision_signal",
    "has_mod_delta",
    "mod_delta_hours_clipped",
    "invalid_date_order",
    "mixed_font_line_count",
    "sensitive_font_line_count",
    "whiteout_overlap_count",
    "borderless_whiteout_count",
    "ela_mean_residual",
    "ela_max_block_mean",
    "ela_median_residual",
    "ela_kurtosis",
    "ela_outlier_ratio",
    "sharpness_median_lap_var",
    "sharpness_outlier_ratio",
    "blur_outlier_ratio",
)

_tamper_onnx_lock = threading.Lock()
_cached_tamper_weights_dir: Optional[Path] = None
_cached_tamper_session: Any = None


def reset_tamper_onnx_session() -> None:
    """Clear the cached ONNX tamper classifier session (intended for tests)."""
    global _cached_tamper_weights_dir, _cached_tamper_session
    with _tamper_onnx_lock:
        _cached_tamper_weights_dir = None
        _cached_tamper_session = None


def _resolve_weights_dir(settings_obj: Any) -> Path:
    raw = getattr(settings_obj, "NLP_WEIGHTS_DIR", None)
    if raw:
        return Path(raw)
    return Path(__file__).resolve().parent / "weights"


def _get_tamper_onnx_session(weights_dir: Path) -> Any:
    """Lazily initialize and cache the CPU ONNX Runtime session for tamper_clf.onnx."""
    global _cached_tamper_weights_dir, _cached_tamper_session
    onnx_path = weights_dir / "tamper_clf.onnx"
    if not onnx_path.is_file():
        return None

    with _tamper_onnx_lock:
        if _cached_tamper_session is not None and _cached_tamper_weights_dir == weights_dir:
            return _cached_tamper_session
        try:
            import onnxruntime as ort

            sess_opts = ort.SessionOptions()
            sess_opts.intra_op_num_threads = 2
            sess = ort.InferenceSession(
                str(onnx_path),
                sess_options=sess_opts,
                providers=["CPUExecutionProvider"],
            )
            _cached_tamper_weights_dir = weights_dir
            _cached_tamper_session = sess
            return sess
        except Exception as exc:
            logger.warning("Failed to load tamper_clf.onnx from %s: %s", onnx_path, exc)
            return None


@dataclass
class ForensicReport:
    """Structured local document forensics output."""

    tamper_risk_score: float
    forensic_flags: list[str] = field(default_factory=list)
    extracted_urls: list[str] = field(default_factory=list)
    qr_payloads: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    prompt_summary: str = ""

    def __post_init__(self) -> None:
        self.tamper_risk_score = round(
            max(0.0, min(1.0, float(self.tamper_risk_score))), 4
        )
        self.forensic_flags = list(self.forensic_flags or [])
        self.extracted_urls = list(self.extracted_urls or [])
        self.qr_payloads = list(self.qr_payloads or [])
        self.metadata = dict(self.metadata or {})
        self.prompt_summary = str(self.prompt_summary or "")

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary representation."""
        return {
            "tamper_risk_score": self.tamper_risk_score,
            "forensic_flags": list(self.forensic_flags),
            "extracted_urls": list(self.extracted_urls),
            "qr_payloads": list(self.qr_payloads),
            "metadata": dict(self.metadata),
            "prompt_summary": self.prompt_summary,
        }


def _normalize_mime_type(mime_type: Optional[str]) -> str:
    normalized = (mime_type or "application/pdf").split(";")[0].strip().lower()
    return normalized or "application/pdf"


def _dedupe_preserve_order(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = str(item or "").strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result


def _extract_urls_from_text(text: str) -> list[str]:
    if not text:
        return []
    raw_urls = _URL_RE.findall(text)
    cleaned = [u.rstrip(".,;:!?") for u in raw_urls]
    return _dedupe_preserve_order(cleaned)


def _is_url_or_email(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    lowered = stripped.lower()
    if lowered.startswith(("http://", "https://", "www.")):
        return True
    return bool(_EMAIL_RE.match(stripped))


def _match_suspicious_editor(
    text: Optional[str], editors: tuple[str, ...]
) -> Optional[str]:
    if not text:
        return None
    lowered = text.lower()
    for editor in editors:
        if editor in lowered:
            return editor
    return None


def _parse_pdf_date(raw: Optional[str]) -> Optional[datetime]:
    """Parse PDF metadata dates (D:YYYYMMDDHHmmSS+HH'mm') or ISO dates into UTC."""
    if not raw:
        return None
    cleaned = str(raw).strip()
    if not cleaned:
        return None

    match = _PDF_DATE_RE.match(cleaned)
    if match:
        try:
            year = int(match.group("year"))
            month = int(match.group("month") or 1)
            day = int(match.group("day") or 1)
            hour = int(match.group("hour") or 0)
            minute = int(match.group("minute") or 0)
            second = int(match.group("second") or 0)
            tz_raw = match.group("tz") or "Z"
            tzinfo = timezone.utc
            if tz_raw != "Z":
                tz_digits = re.sub(r"[':]", "", tz_raw)
                sign = 1 if tz_digits.startswith("+") else -1
                digits = tz_digits[1:]
                tz_h = int(digits[:2]) if len(digits) >= 2 else 0
                tz_m = int(digits[2:4]) if len(digits) >= 4 else 0
                tzinfo = timezone(timedelta(hours=sign * tz_h, minutes=sign * tz_m))
            dt = datetime(year, month, day, hour, minute, second, tzinfo=tzinfo)
            return dt.astimezone(timezone.utc)
        except ValueError:
            pass

    try:
        iso_candidate = cleaned.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso_candidate)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _normalize_font_family(font_name: str) -> str:
    """Normalize a PDF font name to its base family, stripping subset & style."""
    cleaned = _SUBSET_PREFIX_RE.sub("", (font_name or "").strip())
    # Strip style suffixes iteratively (e.g., Arial-BoldItalicMT -> arial)
    prev = None
    while cleaned != prev:
        prev = cleaned
        cleaned = _FONT_STYLE_SUFFIX_RE.sub("", cleaned).strip("-_, ")
    lowered = cleaned.lower()
    # Map common PDF standard aliases
    if lowered in {"times", "timesnewroman", "times-roman", "timesroman"}:
        return "times"
    if lowered in {"helv", "helvetica", "arial", "arialmt"}:
        return lowered
    if lowered in {"cour", "courier", "couriernew"}:
        return "courier"
    return lowered or (font_name or "").lower()


def _is_sensitive_line(text: str) -> bool:
    return bool(_SENSITIVE_LINE_RE.search(text or ""))


def _decode_qr_codes_from_bgr(image_bgr: np.ndarray) -> list[str]:
    """Decode one or more QR code payloads from an OpenCV BGR image."""
    cv2 = _get_cv2()
    if cv2 is None or image_bgr is None or image_bgr.size == 0:
        return []

    detector = cv2.QRCodeDetector()
    payloads: list[str] = []

    def _try_image(img: np.ndarray) -> list[str]:
        found: list[str] = []
        try:
            ok, decoded_info, _, _ = detector.detectAndDecodeMulti(img)
            if ok and decoded_info:
                for val in decoded_info:
                    if val and str(val).strip():
                        found.append(str(val).strip())
        except Exception:
            pass

        if not found:
            try:
                val, _, _ = detector.detectAndDecode(img)
                if val and str(val).strip():
                    found.append(str(val).strip())
            except Exception:
                pass
        return found

    payloads = _try_image(image_bgr)
    if not payloads:
        # Retry with quiet-zone white border padding in case QR touches edges
        padded = cv2.copyMakeBorder(
            image_bgr, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=(255, 255, 255)
        )
        payloads = _try_image(padded)

    if not payloads:
        gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        padded_thresh = cv2.copyMakeBorder(
            thresh, 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=255
        )
        payloads = _try_image(padded_thresh)

    return _dedupe_preserve_order(payloads)


def _merge_visual_lines(raw_lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group horizontally adjacent PyMuPDF text lines sharing a baseline row."""
    horizontal = [
        ln
        for ln in raw_lines
        if ln.get("wmode", 0) == 0
        and any(str(s.get("text", "")).strip() for s in ln.get("spans", []))
    ]
    if not horizontal:
        return []

    sorted_lines = sorted(
        horizontal, key=lambda ln: ((ln["bbox"][1] + ln["bbox"][3]) / 2.0, ln["bbox"][0])
    )
    merged: list[dict[str, Any]] = []
    for ln in sorted_lines:
        bbox = ln["bbox"]
        y_center = (bbox[1] + bbox[3]) / 2.0
        if merged:
            prev = merged[-1]
            pb = prev["bbox"]
            prev_y = (pb[1] + pb[3]) / 2.0
            x_gap = bbox[0] - pb[2]
            if abs(y_center - prev_y) <= 3.5 and -10.0 <= x_gap <= 90.0:
                prev["spans"].extend(ln.get("spans", []))
                prev["bbox"] = (
                    min(pb[0], bbox[0]),
                    min(pb[1], bbox[1]),
                    max(pb[2], bbox[2]),
                    max(pb[3], bbox[3]),
                )
                continue
        merged.append({"bbox": tuple(bbox), "spans": list(ln.get("spans", []))})
    return merged


def _inspect_line_font_anomalies(spans: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Inspect spans of one visual text line for mixed font, size, or color."""
    non_empty = [s for s in spans if str(s.get("text", "")).strip()]
    if len(non_empty) < 2:
        return None

    max_span_size = max(float(s.get("size", 0.0) or 0.0) for s in non_empty)
    meaningful = []
    for span in non_empty:
        txt = str(span.get("text", "")).strip()
        sz = float(span.get("size", 0.0) or 0.0)
        if sz < max_span_size * 0.75 and (
            txt.lower() in _SUPERSCRIPT_TOKENS
            or (len(txt) == 1 and not txt.isalnum())
        ):
            continue
        meaningful.append(span)

    if len(meaningful) < 2:
        return None

    families = {
        _normalize_font_family(str(s.get("font", "")))
        for s in meaningful
        if s.get("font")
    }
    sizes = [float(s.get("size", 0.0) or 0.0) for s in meaningful if s.get("size")]
    non_link_colors = {
        int(s.get("color", 0))
        for s in meaningful
        if not _is_url_or_email(str(s.get("text", "")))
    }

    mixed_family = len(families) > 1
    mixed_size = False
    if sizes:
        size_diff = max(sizes) - min(sizes)
        rel_diff = size_diff / max(max(sizes), 1e-6)
        mixed_size = size_diff >= MIN_FONT_SIZE_DIFF_PT and rel_diff >= MIN_FONT_SIZE_REL_DIFF
    mixed_color = len(non_link_colors) > 1

    if not (mixed_family or mixed_size or mixed_color):
        return None

    line_text = " ".join(str(s.get("text", "")).strip() for s in meaningful)
    reasons: list[str] = []
    if mixed_family:
        reasons.append("family")
    if mixed_size:
        reasons.append("size")
    if mixed_color:
        reasons.append("color")

    return {
        "text": line_text[:120],
        "sensitive": _is_sensitive_line(line_text),
        "reasons": reasons,
        "families": sorted(families),
        "sizes": sorted({round(sz, 2) for sz in sizes}),
    }


def _rect_intersection_area(
    r1: tuple[float, float, float, float],
    r2: tuple[float, float, float, float],
) -> tuple[float, float, float]:
    ix0 = max(r1[0], r2[0])
    iy0 = max(r1[1], r2[1])
    ix1 = min(r1[2], r2[2])
    iy1 = min(r1[3], r2[3])
    iw = max(0.0, ix1 - ix0)
    ih = max(0.0, iy1 - iy0)
    return iw * ih, iw, ih


def _is_light_opaque_rect(drawing: dict[str, Any], page_area: float) -> bool:
    fill = drawing.get("fill")
    if not fill or not isinstance(fill, (tuple, list)):
        return False
    fill_opacity = drawing.get("fill_opacity")
    if fill_opacity is not None and float(fill_opacity) < 0.8:
        return False
    if len(fill) == 1:
        is_light = float(fill[0]) >= 0.90
    else:
        is_light = all(float(c) >= 0.90 for c in fill[:3])
    if not is_light:
        return False

    rect = drawing.get("rect")
    if rect is None:
        return False
    rw = float(rect.x1 - rect.x0)
    rh = float(rect.y1 - rect.y0)
    if rw < 4.0 or rh < 4.0:
        return False
    area = rw * rh
    # Ignore full-page background rectangles
    if page_area > 0 and area >= 0.70 * page_area:
        return False
    return True


def _is_borderless_or_light_stroke(drawing: dict[str, Any]) -> bool:
    stroke = drawing.get("color")
    if stroke is None:
        return True
    if float(drawing.get("stroke_opacity", 1.0) or 0.0) < 0.15:
        return True
    if isinstance(stroke, (tuple, list)):
        if len(stroke) == 1:
            return float(stroke[0]) >= 0.85
        return all(float(c) >= 0.85 for c in stroke[:3])
    return False


def _analyze_pdf_forensics(document_bytes: bytes) -> dict[str, Any]:
    """Run PyMuPDF metadata, revision, font-span, whiteout, link, and QR checks."""
    import pymupdf

    flags: list[str] = []
    urls: list[str] = []
    qr_payloads: list[str] = []
    weights: dict[str, float] = {}

    eof_count = len(re.findall(rb"%%EOF", document_bytes))
    prev_count = len(re.findall(rb"/Prev\b", document_bytes))
    has_signature = bool(
        re.search(rb"/ByteRange\b", document_bytes)
        and re.search(rb"/Sig\b", document_bytes)
    )

    doc = None
    try:
        doc = pymupdf.open(stream=document_bytes, filetype="pdf")
        page_count = len(doc)
        xref_length = int(doc.xref_length())
        raw_meta = dict(doc.metadata or {})

        producer = str(raw_meta.get("producer") or "").strip()
        creator = str(raw_meta.get("creator") or "").strip()
        creation_raw = str(raw_meta.get("creationDate") or "").strip()
        mod_raw = str(raw_meta.get("modDate") or "").strip()

        matched_producer = _match_suspicious_editor(producer, SUSPICIOUS_PDF_EDITORS)
        matched_creator = _match_suspicious_editor(creator, SUSPICIOUS_PDF_EDITORS)
        matched_editor = matched_producer or matched_creator
        if matched_editor:
            flags.append(f"suspicious_pdf_editor:{matched_editor}")
            weights["suspicious_editor"] = 0.40

        creation_dt = _parse_pdf_date(creation_raw)
        mod_dt = _parse_pdf_date(mod_raw)
        mod_delta_hours: Optional[float] = None
        if creation_dt and mod_dt:
            mod_delta_hours = round(
                (mod_dt - creation_dt).total_seconds() / 3600.0, 2
            )
            if mod_delta_hours < -1.0:
                flags.append("pdf_invalid_date_order")
                weights["date_anomaly"] = 0.20
            elif mod_delta_hours >= LARGE_MOD_CREATION_DELTA_DAYS * 24.0:
                flags.append("pdf_large_post_issuance_edit")
                weights["date_anomaly"] = 0.25
            elif mod_delta_hours > MIN_MOD_CREATION_DELTA_HOURS:
                flags.append("pdf_post_issuance_edit")
                weights["date_anomaly"] = 0.15

        if (eof_count >= 2 or prev_count >= 1) and (not has_signature or eof_count >= 3):
            flags.append("pdf_incremental_revisions")
            weights["incremental_revisions"] = 0.20 if eof_count >= 3 else 0.12

        mixed_font_lines: list[dict[str, Any]] = []
        sensitive_font_lines: list[dict[str, Any]] = []
        whiteout_overlaps: list[dict[str, Any]] = []
        borderless_whiteouts = 0

        scan_limit = min(page_count, MAX_PDF_SCAN_PAGES)
        qr_limit = min(page_count, MAX_QR_RASTER_PAGES)

        for idx in range(scan_limit):
            page = doc[idx]
            page_rect = page.rect
            page_area = float(page_rect.width * page_rect.height)

            for link in page.get_links() or []:
                uri = str(link.get("uri") or "").strip()
                if uri:
                    urls.append(uri)

            text_dict = page.get_text("dict") or {}
            page_lines: list[dict[str, Any]] = []
            span_bboxes: list[tuple[float, float, float, float]] = []
            page_text_parts: list[str] = []

            for block in text_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    page_lines.append(line)
                    for span in line.get("spans", []):
                        txt = str(span.get("text", ""))
                        if txt.strip():
                            page_text_parts.append(txt)
                            bbox = span.get("bbox")
                            if bbox and len(bbox) == 4:
                                span_bboxes.append(tuple(float(v) for v in bbox))

            urls.extend(_extract_urls_from_text(" ".join(page_text_parts)))

            for visual_line in _merge_visual_lines(page_lines):
                anomaly = _inspect_line_font_anomalies(visual_line["spans"])
                if anomaly:
                    anomaly["page"] = idx + 1
                    mixed_font_lines.append(anomaly)
                    if anomaly["sensitive"]:
                        sensitive_font_lines.append(anomaly)

            # Whiteout rectangle overlap check
            drawings = page.get_drawings() or []
            for drawing in drawings:
                if not _is_light_opaque_rect(drawing, page_area):
                    continue
                rect = drawing["rect"]
                r_tuple = (
                    float(rect.x0),
                    float(rect.y0),
                    float(rect.x1),
                    float(rect.y1),
                )
                for sb in span_bboxes:
                    area, iw, ih = _rect_intersection_area(r_tuple, sb)
                    if area > 0.0 and iw >= 3.0 and ih >= 3.0:
                        is_borderless = _is_borderless_or_light_stroke(drawing)
                        if is_borderless:
                            borderless_whiteouts += 1
                        whiteout_overlaps.append(
                            {
                                "page": idx + 1,
                                "rect": [round(v, 2) for v in r_tuple],
                                "borderless": is_borderless,
                            }
                        )
                        break

            if idx < qr_limit:
                cv2 = _get_cv2()
                if cv2 is not None:
                    pix = page.get_pixmap(dpi=QR_RASTER_DPI)
                    arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                        pix.height, pix.width, pix.n
                    )
                    if pix.n == 4:
                        bgr = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
                    elif pix.n == 3:
                        bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
                    else:
                        bgr = cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
                    page_qrs = _decode_qr_codes_from_bgr(bgr)
                    qr_payloads.extend(page_qrs)
                    for qr_val in page_qrs:
                        urls.extend(_extract_urls_from_text(qr_val))

        if sensitive_font_lines:
            flags.append("sensitive_line_font_anomaly")
            weights["font_anomaly"] = 0.40 if len(sensitive_font_lines) == 1 else 0.45
        elif mixed_font_lines:
            flags.append("mixed_font_line")
            weights["font_anomaly"] = 0.30 if len(mixed_font_lines) == 1 else 0.40

        if whiteout_overlaps:
            flags.append("whiteout_rect_over_text")
            base_whiteout = 0.45 if borderless_whiteouts > 0 else 0.40
            if len(whiteout_overlaps) >= 2:
                base_whiteout = min(0.50, base_whiteout + 0.05)
            weights["whiteout"] = base_whiteout

        metadata: dict[str, Any] = {
            "kind": "pdf",
            "page_count": page_count,
            "xref_length": xref_length,
            "eof_count": eof_count,
            "prev_count": prev_count,
            "has_digital_signature": has_signature,
            "producer": producer,
            "creator": creator,
            "creation_date": creation_raw,
            "mod_date": mod_raw,
            "mod_creation_delta_hours": mod_delta_hours,
            "mixed_font_line_count": len(mixed_font_lines),
            "sensitive_font_line_count": len(sensitive_font_lines),
            "whiteout_overlap_count": len(whiteout_overlaps),
            "borderless_whiteout_count": borderless_whiteouts,
            "cv2_unavailable": _get_cv2() is None,
        }

        return {
            "flags": _dedupe_preserve_order(flags),
            "urls": _dedupe_preserve_order(urls),
            "qr_payloads": _dedupe_preserve_order(qr_payloads),
            "weights": weights,
            "metadata": metadata,
        }
    finally:
        if doc is not None:
            try:
                doc.close()
            except Exception:
                pass


def _extract_image_software_tags(img: Image.Image) -> dict[str, str]:
    """Collect EXIF and PNG/info software-related tags from a PIL image."""
    tags: dict[str, str] = {}
    try:
        exif = img.getexif()
        if exif:
            for tag_id, val in exif.items():
                name = ExifTags.TAGS.get(tag_id, str(tag_id))
                if name in {"Software", "ProcessingSoftware", "Artist", "ImageDescription"}:
                    if val:
                        tags[name] = str(val).strip()
    except Exception:
        pass

    for key in ("Software", "software", "Creator", "creator", "Producer", "producer"):
        if key in img.info and img.info[key]:
            tags.setdefault(key, str(img.info[key]).strip())
    return tags


def _compute_jpeg_ela_metrics(rgb: np.ndarray) -> dict[str, float]:
    """Re-save RGB image at JPEG quality 90 and compute block-wise ELA metrics."""
    pil_rgb = Image.fromarray(rgb, mode="RGB")
    buf = io.BytesIO()
    pil_rgb.save(buf, format="JPEG", quality=90)
    buf.seek(0)
    with Image.open(buf) as resaved_img:
        resaved = np.asarray(resaved_img.convert("RGB"), dtype=np.float32)

    diff = np.mean(np.abs(rgb.astype(np.float32) - resaved), axis=2)
    h, w = diff.shape
    bh = min(16, max(1, h))
    bw = min(16, max(1, w))
    rows = max(1, h // bh)
    cols = max(1, w // bw)
    trimmed = diff[: rows * bh, : cols * bw]
    blocks = trimmed.reshape(rows, bh, cols, bw).transpose(0, 2, 1, 3)

    block_means = blocks.mean(axis=(2, 3)).ravel()
    block_maxes = blocks.max(axis=(2, 3)).ravel()

    mean_res = float(np.mean(block_means))
    std_res = float(np.std(block_means))
    max_block_mean = float(np.max(block_means))
    max_pixel_res = float(np.max(block_maxes))
    median_res = float(np.median(block_means))
    mad_res = float(np.median(np.abs(block_means - median_res)))

    if std_res > 1e-6 and len(block_means) >= 4:
        kurtosis = float(np.mean(((block_means - mean_res) / std_res) ** 4) - 3.0)
    else:
        kurtosis = 0.0

    # Magnitude floor (>= 4.0) prevents near-zero rounding noise from inflating outliers.
    outlier_thresh = max(
        median_res + 4.0 * max(mad_res * 1.4826, 0.5),
        mean_res * 2.5,
        4.0,
    )
    outlier_ratio = float(np.mean(block_means > outlier_thresh))

    return {
        "mean_residual": round(mean_res, 4),
        "max_block_mean": round(max_block_mean, 4),
        "max_pixel_residual": round(max_pixel_res, 4),
        "median_residual": round(median_res, 4),
        "kurtosis": round(kurtosis, 4),
        "outlier_ratio": round(outlier_ratio, 4),
    }


def _compute_laplacian_sharpness_metrics(rgb: np.ndarray) -> dict[str, float]:
    """Compute local Laplacian sharpness variance outlier ratios across grid patches."""
    cv2 = _get_cv2()
    if cv2 is not None:
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        lap = cv2.Laplacian(gray, cv2.CV_64F)
    else:
        rgb_f = rgb.astype(np.float64)
        gray = (
            0.299 * rgb_f[:, :, 0]
            + 0.587 * rgb_f[:, :, 1]
            + 0.114 * rgb_f[:, :, 2]
        )
        padded = np.pad(gray, 1, mode="reflect")
        lap = (
            padded[:-2, 1:-1]
            + padded[2:, 1:-1]
            + padded[1:-1, :-2]
            + padded[1:-1, 2:]
            - 4.0 * gray
        )
    h, w = gray.shape

    gh = max(2, min(12, max(4, h // 32))) if h >= 64 else max(1, h // 16)
    gw = max(2, min(12, max(4, w // 32))) if w >= 64 else max(1, w // 16)
    if gh < 2 or gw < 2:
        return {
            "median_lap_var": 0.0,
            "sharpness_outlier_ratio": 0.0,
            "blur_outlier_ratio": 0.0,
        }

    sh = (h // gh) * gh
    sw = (w // gw) * gw
    g_patches = gray[:sh, :sw].reshape(gh, sh // gh, gw, sw // gw).transpose(0, 2, 1, 3)
    l_patches = lap[:sh, :sw].reshape(gh, sh // gh, gw, sw // gw).transpose(0, 2, 1, 3)

    patch_stds = g_patches.std(axis=(2, 3)).ravel()
    lap_vars = l_patches.var(axis=(2, 3)).ravel()

    median_all = float(np.median(lap_vars))
    blur_ratio = (
        float(np.mean(lap_vars < 0.08 * median_all)) if median_all >= 20.0 else 0.0
    )

    active = lap_vars[patch_stds >= 5.0]
    if len(active) >= 4:
        log_vars = np.log1p(active)
        lmed = float(np.median(log_vars))
        lmad = float(np.median(np.abs(log_vars - lmed)))
        signed_z = (log_vars - lmed) / max(lmad * 1.4826, 0.35)
        pos_outlier_ratio = float(np.mean(signed_z > 3.5))
        # Negative outliers only indicate localized blur on continuous images
        # (not sparse text-edge patches on white document backgrounds).
        active_frac = len(active) / max(1, len(lap_vars))
        neg_outlier_ratio = (
            float(np.mean(signed_z < -3.5)) if active_frac >= 0.75 else 0.0
        )
        sharpness_outlier_ratio = max(pos_outlier_ratio, neg_outlier_ratio)
    else:
        sharpness_outlier_ratio = 0.0

    return {
        "median_lap_var": round(median_all, 4),
        "sharpness_outlier_ratio": round(sharpness_outlier_ratio, 4),
        "blur_outlier_ratio": round(blur_ratio, 4),
    }


def _analyze_image_forensics(document_bytes: bytes) -> dict[str, Any]:
    """Run EXIF/Software, QR decoding, JPEG ELA, and Laplacian sharpness checks."""
    flags: list[str] = []
    urls: list[str] = []
    weights: dict[str, float] = {}

    with Image.open(io.BytesIO(document_bytes)) as img:
        img_format = str(img.format or "").upper()
        width, height = img.size
        software_tags = _extract_image_software_tags(img)
        rgb = np.asarray(img.convert("RGB"), dtype=np.uint8)

    matched_editor: Optional[str] = None
    for tag_val in software_tags.values():
        matched_editor = _match_suspicious_editor(tag_val, SUSPICIOUS_IMAGE_EDITORS)
        if matched_editor:
            break
    if matched_editor:
        flags.append(f"suspicious_image_software:{matched_editor}")
        weights["suspicious_software"] = 0.40

    cv2 = _get_cv2()
    if cv2 is not None:
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        qr_payloads = _decode_qr_codes_from_bgr(bgr)
        for qr_val in qr_payloads:
            urls.extend(_extract_urls_from_text(qr_val))
    else:
        qr_payloads = []

    ela = _compute_jpeg_ela_metrics(rgb)
    sharpness = _compute_laplacian_sharpness_metrics(rgb)

    is_ela_anomaly = (
        ela["outlier_ratio"] >= 0.005
        and ela["max_block_mean"] >= 6.0
        and (
            ela["kurtosis"] >= 5.0
            or ela["max_block_mean"] >= max(ela["median_residual"] * 5.0, 12.0)
        )
    ) or (ela["max_block_mean"] >= 20.0 and ela["outlier_ratio"] >= 0.002)

    if is_ela_anomaly:
        flags.append("image_ela_anomaly")
        weights["ela"] = 0.55 if ela["max_block_mean"] >= 25.0 else 0.45

    has_sharp_outlier = 0.0 < sharpness["sharpness_outlier_ratio"] <= 0.30
    has_blur_outlier = 0.0 < sharpness["blur_outlier_ratio"] <= 0.25
    if has_sharp_outlier or has_blur_outlier:
        flags.append("image_sharpness_outlier")
        weights["sharpness"] = 0.35

    metadata: dict[str, Any] = {
        "kind": "image",
        "image_format": img_format,
        "dimensions": [width, height],
        "software_tags": software_tags,
        "ela": ela,
        "sharpness": sharpness,
        "cv2_unavailable": cv2 is None,
    }

    return {
        "flags": _dedupe_preserve_order(flags),
        "urls": _dedupe_preserve_order(urls),
        "qr_payloads": _dedupe_preserve_order(qr_payloads),
        "weights": weights,
        "metadata": metadata,
    }


def _build_prompt_summary(
    score: float,
    flags: list[str],
    urls: list[str],
    qr_payloads: list[str],
    mime_type: str,
) -> str:
    """Create a concise forensic summary suitable for Vision LLM prompts."""
    if score >= 0.75:
        tier = "HIGH"
    elif score >= 0.40:
        tier = "MEDIUM"
    else:
        tier = "LOW"

    parts = [f"Forensic Risk: {tier} (score={score:.2f}, mime={mime_type})."]
    if flags:
        parts.append(f"Flags: {', '.join(flags[:8])}.")
    else:
        parts.append("Flags: none.")
    if qr_payloads:
        parts.append(f"QR Payloads ({len(qr_payloads)}): {'; '.join(qr_payloads[:3])}.")
    if urls:
        parts.append(f"URLs ({len(urls)}): {'; '.join(urls[:3])}.")
    return " ".join(parts)[:600]


def extract_forensic_features_from_analysis(
    analysis: dict[str, Any], byte_size: int
) -> list[float]:
    """Extract the ordered 24-element numeric feature vector from local forensic signals."""
    meta = analysis.get("metadata") or {}
    flags = set(analysis.get("flags") or [])
    kind = str(meta.get("kind") or "").lower()
    is_pdf = 1.0 if kind == "pdf" else 0.0
    is_image = 1.0 if kind == "image" else 0.0
    log_byte_size = float(math.log1p(max(0, int(byte_size))))
    suspicious_editor = 1.0 if any(
        f.startswith(("suspicious_pdf_editor:", "suspicious_image_software:"))
        for f in flags
    ) else 0.0

    if is_pdf:
        mod_delta = meta.get("mod_creation_delta_hours")
        has_mod = 1.0 if mod_delta is not None else 0.0
        mod_clipped = (
            max(0.0, min(8760.0, float(mod_delta))) if mod_delta is not None else 0.0
        )
        invalid_order = 1.0 if (mod_delta is not None and float(mod_delta) < -1.0) else 0.0
        return [
            1.0,
            0.0,
            log_byte_size,
            suspicious_editor,
            float(meta.get("page_count", 0) or 0),
            float(meta.get("eof_count", 0) or 0),
            float(meta.get("prev_count", 0) or 0),
            1.0 if meta.get("has_digital_signature") else 0.0,
            1.0 if "pdf_incremental_revisions" in flags else 0.0,
            has_mod,
            mod_clipped,
            invalid_order,
            float(meta.get("mixed_font_line_count", 0) or 0),
            float(meta.get("sensitive_font_line_count", 0) or 0),
            float(meta.get("whiteout_overlap_count", 0) or 0),
            float(meta.get("borderless_whiteout_count", 0) or 0),
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
        ]

    ela = meta.get("ela") or {}
    sharp = meta.get("sharpness") or {}
    return [
        0.0,
        is_image,
        log_byte_size,
        suspicious_editor,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        float(ela.get("mean_residual", 0.0) or 0.0),
        float(ela.get("max_block_mean", 0.0) or 0.0),
        float(ela.get("median_residual", 0.0) or 0.0),
        float(ela.get("kurtosis", 0.0) or 0.0),
        float(ela.get("outlier_ratio", 0.0) or 0.0),
        float(sharp.get("median_lap_var", 0.0) or 0.0),
        float(sharp.get("sharpness_outlier_ratio", 0.0) or 0.0),
        float(sharp.get("blur_outlier_ratio", 0.0) or 0.0),
    ]


def extract_forensic_features(
    document_bytes: bytes, mime_type: str = "application/pdf"
) -> list[float]:
    """Compute the ordered 24-element forensic feature vector directly from raw bytes."""
    if not document_bytes:
        return [0.0] * len(FORENSIC_FEATURE_NAMES)
    normalized_mime = _normalize_mime_type(mime_type)
    if normalized_mime == "application/pdf" or normalized_mime.endswith("/pdf"):
        analysis = _analyze_pdf_forensics(document_bytes)
    elif normalized_mime.startswith("image/"):
        analysis = _analyze_image_forensics(document_bytes)
    else:
        analysis = {"flags": [], "metadata": {"kind": "unsupported"}}
    return extract_forensic_features_from_analysis(analysis, len(document_bytes))


def _predict_tamper_onnx_prob(
    features: list[float], settings_obj: Any
) -> Optional[float]:
    """Run lazy CPU ONNX inference for `tamper_clf.onnx`; return class-1 prob or None."""
    if not bool(getattr(settings_obj, "ENABLE_ONNX_NLP", True)):
        return None
    sess = _get_tamper_onnx_session(_resolve_weights_dir(settings_obj))
    if sess is None:
        return None
    try:
        input_name = sess.get_inputs()[0].name
        arr = np.asarray([features], dtype=np.float32)
        outputs = sess.run(None, {input_name: arr})
        probs = outputs[1] if len(outputs) > 1 else outputs[0]
        if isinstance(probs, list) and probs and isinstance(probs[0], dict):
            return float(probs[0].get(1, probs[0].get("1", 0.0)))
        probs_arr = np.asarray(probs, dtype=np.float32)
        if probs_arr.ndim == 2 and probs_arr.shape[1] >= 2:
            return float(probs_arr[0, 1])
        return float(probs_arr.ravel()[0])
    except Exception as exc:
        logger.warning("tamper_clf.onnx inference failed, falling back to heuristic: %s", exc)
        return None


def analyze_document_forensics(
    document_bytes: bytes,
    mime_type: str = "application/pdf",
    settings_obj: Any = None,
    *,
    force_run: bool = False,
) -> ForensicReport:
    """Analyze a PDF or image buffer for structural, metadata, and pixel tampering.

    Respects `settings_obj.NLP_BACKEND == "mock"` by returning a fast, low-risk
    baseline report (`tamper_risk_score=0.05`) unless `force_run=True` is passed.
    """
    if settings_obj is None:
        from app.core.config import settings as default_settings

        settings_obj = default_settings

    normalized_mime = _normalize_mime_type(mime_type)
    if not document_bytes:
        return ForensicReport(
            tamper_risk_score=0.0,
            forensic_flags=[],
            extracted_urls=[],
            qr_payloads=[],
            metadata={"mime_type": normalized_mime, "empty": True, "byte_size": 0},
            prompt_summary="No document bytes provided for forensic analysis.",
        )

    doc_sha256 = hashlib.sha256(document_bytes).hexdigest()
    nlp_backend = str(getattr(settings_obj, "NLP_BACKEND", "local") or "local").strip().lower()
    if nlp_backend == "mock" and not force_run:
        return ForensicReport(
            tamper_risk_score=MOCK_TAMPER_RISK_SCORE,
            forensic_flags=[],
            extracted_urls=[],
            qr_payloads=[],
            metadata={
                "backend": "mock",
                "forensic_scorer": "mock",
                "mime_type": normalized_mime,
                "sha256": doc_sha256,
                "byte_size": len(document_bytes),
            },
            prompt_summary=(
                f"Forensic Risk: LOW (score={MOCK_TAMPER_RISK_SCORE:.2f}, "
                "mime=" + normalized_mime + "). Backend=mock; deep inspection skipped."
            ),
        )

    try:
        if normalized_mime == "application/pdf" or normalized_mime.endswith("/pdf"):
            result = _analyze_pdf_forensics(document_bytes)
        elif normalized_mime.startswith("image/"):
            result = _analyze_image_forensics(document_bytes)
        elif normalized_mime.startswith("text/"):
            text_content = document_bytes.decode("utf-8", errors="replace")
            result = {
                "flags": [],
                "urls": _extract_urls_from_text(text_content),
                "qr_payloads": [],
                "weights": {},
                "metadata": {"kind": "text"},
            }
        else:
            result = {
                "flags": [],
                "urls": [],
                "qr_payloads": [],
                "weights": {},
                "metadata": {"kind": "unsupported"},
            }

        heuristic_score = round(max(0.0, min(1.0, float(sum(result["weights"].values())))), 4)
        onnx_prob: Optional[float] = None
        if normalized_mime == "application/pdf" or normalized_mime.endswith("/pdf") or normalized_mime.startswith("image/"):
            features = extract_forensic_features_from_analysis(result, len(document_bytes))
            onnx_prob = _predict_tamper_onnx_prob(features, settings_obj)

        if onnx_prob is not None:
            onnx_prob_clamped = round(max(0.0, min(1.0, float(onnx_prob))), 4)
            score = round(
                max(0.0, min(1.0, 0.75 * heuristic_score + 0.25 * onnx_prob_clamped)),
                4,
            )
            forensic_scorer = "onnx+heuristic"
        else:
            score = heuristic_score
            forensic_scorer = "heuristic"

        flags = result["flags"]
        urls = result["urls"]
        qr_payloads = result["qr_payloads"]

        metadata = {
            "backend": "local",
            "forensic_scorer": forensic_scorer,
            "heuristic_tamper_score": heuristic_score,
            **({"onnx_tamper_prob": round(max(0.0, min(1.0, float(onnx_prob))), 4)} if onnx_prob is not None else {}),
            "mime_type": normalized_mime,
            "sha256": doc_sha256,
            "byte_size": len(document_bytes),
            "signal_weights": {k: round(v, 4) for k, v in result["weights"].items()},
            **result["metadata"],
        }
        prompt_summary = _build_prompt_summary(
            score, flags, urls, qr_payloads, normalized_mime
        )
        return ForensicReport(
            tamper_risk_score=score,
            forensic_flags=flags,
            extracted_urls=urls,
            qr_payloads=qr_payloads,
            metadata=metadata,
            prompt_summary=prompt_summary,
        )
    except Exception as exc:
        logger.warning("Document forensic analysis failed: %s", exc)
        return ForensicReport(
            tamper_risk_score=0.55,
            forensic_flags=["forensic_parse_error"],
            extracted_urls=[],
            qr_payloads=[],
            metadata={
                "backend": "local",
                "mime_type": normalized_mime,
                "sha256": doc_sha256,
                "byte_size": len(document_bytes),
                "error": str(exc),
            },
            prompt_summary=(
                f"Forensic Risk: MODERATE (score=0.55, mime={normalized_mime}). "
                f"Flags: forensic_parse_error ({exc})."
            )[:600],
        )


async def analyze_document_forensics_async(
    document_bytes: bytes,
    mime_type: str = "application/pdf",
    settings_obj: Any = None,
    *,
    force_run: bool = False,
) -> ForensicReport:
    """Run blocking local document forensics in a background worker thread."""
    return await asyncio.to_thread(
        analyze_document_forensics,
        document_bytes,
        mime_type,
        settings_obj,
        force_run=force_run,
    )
