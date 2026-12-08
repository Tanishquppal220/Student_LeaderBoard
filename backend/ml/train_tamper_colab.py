"""Self-contained training script for the document/image tamper classifier (Colab).

Generates a diverse synthetic + augmented corpus of PDFs and images (clean native
PDFs, clean scanned/compressed PDFs, clean certificates/JPEGs/PNGs, hard negatives,
and tampered documents with font-span mismatches, opaque whiteout rectangles,
Canva/Photoshop/iLovePDF metadata, incremental revisions, JPEG ELA splices, and
blurred patches), extracts the exact 24-feature vector matching
`app.services.nlp.document_forensics.extract_forensic_features`, trains a
calibrated classifier, evaluates ROC-AUC / PR-AUC / Macro-F1 / ECE, verifies
ONNX parity, and exports `tamper_clf.onnx` + `tamper_metrics.json`.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)
from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np
import onnxruntime as ort
import pymupdf
from PIL import Image, ImageDraw, ImageFilter, PngImagePlugin
from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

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

CLEAN_PRODUCERS: tuple[str, ...] = (
    "ReportLab PDF Library",
    "LaTeX with hyperref",
    "Skia/PDF m124 Google Docs",
    "LibreOffice 24.2",
    "Microsoft Word for Microsoft 365",
    "macOS Quartz PDFContext",
    "wkhtmltopdf 0.12.6",
    "Chrome PDFium",
)

MIN_FONT_SIZE_DIFF_PT = 1.5
MIN_FONT_SIZE_REL_DIFF = 0.12
_SUBSET_PREFIX_RE = re.compile(r"^[A-Z]{6}\+")
_FONT_STYLE_SUFFIX_RE = re.compile(
    r"[-,_ ]?(?:bolditalic|boldoblique|semibold|demibold|extrabold|ultrabold|"
    r"bold|italic|oblique|regular|medium|light|thin|black|heavy|condensed|"
    r"narrow|book|roman|psmt|mt|ps)+$",
    re.IGNORECASE,
)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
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
    r"|\b[A-Z]{2,}[-/]?\d{3,}\b",
    re.IGNORECASE,
)
_SUPERSCRIPT_TOKENS = frozenset({"st", "nd", "rd", "th", "*", "†", "‡", "®", "™", "©"})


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
            return datetime(year, month, day, hour, minute, second, tzinfo=tzinfo).astimezone(
                timezone.utc
            )
        except ValueError:
            pass
    return None


def _normalize_font_family(font_name: str) -> str:
    cleaned = _SUBSET_PREFIX_RE.sub("", (font_name or "").strip())
    prev = None
    while cleaned != prev:
        prev = cleaned
        cleaned = _FONT_STYLE_SUFFIX_RE.sub("", cleaned).strip("-_, ")
    lowered = cleaned.lower()
    if lowered in {"times", "timesnewroman", "times-roman", "timesroman"}:
        return "times"
    if lowered in {"helv", "helvetica", "arial", "arialmt"}:
        return lowered
    if lowered in {"cour", "courier", "couriernew"}:
        return "courier"
    return lowered or (font_name or "").lower()


def _is_url_or_email(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return False
    lowered = stripped.lower()
    if lowered.startswith(("http://", "https://", "www.")):
        return True
    return bool(_EMAIL_RE.match(stripped))


def _merge_visual_lines(raw_lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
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
    return {"sensitive": bool(_SENSITIVE_LINE_RE.search(line_text))}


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


def _compute_jpeg_ela_metrics(rgb: np.ndarray) -> dict[str, float]:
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

    mean_res = float(np.mean(block_means))
    std_res = float(np.std(block_means))
    max_block_mean = float(np.max(block_means))
    median_res = float(np.median(block_means))
    mad_res = float(np.median(np.abs(block_means - median_res)))

    if std_res > 1e-6 and len(block_means) >= 4:
        kurtosis = float(np.mean(((block_means - mean_res) / std_res) ** 4) - 3.0)
    else:
        kurtosis = 0.0

    outlier_thresh = max(
        median_res + 4.0 * max(mad_res * 1.4826, 0.5),
        mean_res * 2.5,
        4.0,
    )
    outlier_ratio = float(np.mean(block_means > outlier_thresh))
    return {
        "mean_residual": round(mean_res, 4),
        "max_block_mean": round(max_block_mean, 4),
        "median_residual": round(median_res, 4),
        "kurtosis": round(kurtosis, 4),
        "outlier_ratio": round(outlier_ratio, 4),
    }


def _compute_laplacian_sharpness_metrics(rgb: np.ndarray) -> dict[str, float]:
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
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


def extract_forensic_features(document_bytes: bytes, mime_type: str) -> list[float]:
    """Extract the exact 24-element forensic feature vector matching backend inference."""
    byte_size = len(document_bytes)
    log_byte_size = float(math.log1p(byte_size))
    if mime_type == "application/pdf":
        eof_count = len(re.findall(rb"%%EOF", document_bytes))
        prev_count = len(re.findall(rb"/Prev\b", document_bytes))
        has_sig = bool(
            re.search(rb"/ByteRange\b", document_bytes)
            and re.search(rb"/Sig\b", document_bytes)
        )
        doc = pymupdf.open(stream=document_bytes, filetype="pdf")
        try:
            page_count = len(doc)
            raw_meta = dict(doc.metadata or {})
            producer = str(raw_meta.get("producer") or "").strip()
            creator = str(raw_meta.get("creator") or "").strip()
            suspicious_editor = 1.0 if (
                _match_suspicious_editor(producer, SUSPICIOUS_PDF_EDITORS)
                or _match_suspicious_editor(creator, SUSPICIOUS_PDF_EDITORS)
            ) else 0.0
            c_dt = _parse_pdf_date(str(raw_meta.get("creationDate") or ""))
            m_dt = _parse_pdf_date(str(raw_meta.get("modDate") or ""))
            mod_delta: Optional[float] = None
            if c_dt and m_dt:
                mod_delta = round((m_dt - c_dt).total_seconds() / 3600.0, 2)
            incr_sig = 1.0 if (
                (eof_count >= 2 or prev_count >= 1) and (not has_sig or eof_count >= 3)
            ) else 0.0
            mixed_cnt = 0
            sens_cnt = 0
            wo_cnt = 0
            bwo_cnt = 0
            for idx in range(min(page_count, 5)):
                page = doc[idx]
                page_area = float(page.rect.width * page.rect.height)
                text_dict = page.get_text("dict") or {}
                page_lines: list[dict[str, Any]] = []
                span_bboxes: list[tuple[float, float, float, float]] = []
                for block in text_dict.get("blocks", []):
                    if block.get("type") != 0:
                        continue
                    for line in block.get("lines", []):
                        page_lines.append(line)
                        for span in line.get("spans", []):
                            if str(span.get("text", "")).strip() and span.get("bbox"):
                                span_bboxes.append(tuple(float(v) for v in span["bbox"]))
                for vline in _merge_visual_lines(page_lines):
                    anom = _inspect_line_font_anomalies(vline["spans"])
                    if anom:
                        mixed_cnt += 1
                        if anom["sensitive"]:
                            sens_cnt += 1
                for drw in page.get_drawings() or []:
                    if not _is_light_opaque_rect(drw, page_area):
                        continue
                    r = drw["rect"]
                    rt = (float(r.x0), float(r.y0), float(r.x1), float(r.y1))
                    for sb in span_bboxes:
                        area, iw, ih = _rect_intersection_area(rt, sb)
                        if area > 0.0 and iw >= 3.0 and ih >= 3.0:
                            wo_cnt += 1
                            if _is_borderless_or_light_stroke(drw):
                                bwo_cnt += 1
                            break
        finally:
            doc.close()

        has_mod = 1.0 if mod_delta is not None else 0.0
        mod_clipped = (
            max(0.0, min(8760.0, float(mod_delta))) if mod_delta is not None else 0.0
        )
        invalid_order = 1.0 if (mod_delta is not None and mod_delta < -1.0) else 0.0
        return [
            1.0,
            0.0,
            log_byte_size,
            suspicious_editor,
            float(page_count),
            float(eof_count),
            float(prev_count),
            1.0 if has_sig else 0.0,
            incr_sig,
            has_mod,
            mod_clipped,
            invalid_order,
            float(mixed_cnt),
            float(sens_cnt),
            float(wo_cnt),
            float(bwo_cnt),
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
        ]

    # Image branch
    with Image.open(io.BytesIO(document_bytes)) as img:
        tags: list[str] = []
        exif = img.getexif()
        if exif:
            for val in exif.values():
                if val:
                    tags.append(str(val))
        for k in ("Software", "software", "Creator", "creator", "Producer", "producer"):
            if k in img.info and img.info[k]:
                tags.append(str(img.info[k]))
        rgb = np.asarray(img.convert("RGB"), dtype=np.uint8)

    suspicious_editor = 1.0 if any(
        _match_suspicious_editor(t, SUSPICIOUS_IMAGE_EDITORS) for t in tags
    ) else 0.0
    ela = _compute_jpeg_ela_metrics(rgb)
    sharp = _compute_laplacian_sharpness_metrics(rgb)
    return [
        0.0,
        1.0,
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
        float(ela["mean_residual"]),
        float(ela["max_block_mean"]),
        float(ela["median_residual"]),
        float(ela["kurtosis"]),
        float(ela["outlier_ratio"]),
        float(sharp["median_lap_var"]),
        float(sharp["sharpness_outlier_ratio"]),
        float(sharp["blur_outlier_ratio"]),
    ]


def _synth_pdf(rng: np.random.Generator, variant: str) -> tuple[bytes, int]:
    """Generate a synthetic PDF belonging to a specific clean or tampered variant."""
    doc = pymupdf.open()
    names = ["Priya Sharma", "Aarav Patel", "Neha Verma", "Rohan Gupta", "Ishita Nair"]
    companies = ["Google India", "Microsoft", "Atlassian", "Razorpay", "Acme Labs"]
    student = names[int(rng.integers(0, len(names)))]
    company = companies[int(rng.integers(0, len(companies)))]
    stipend = int(rng.integers(15, 85)) * 1000

    base_dt = datetime(2026, int(rng.integers(1, 7)), int(rng.integers(1, 25)), 10, 0, tzinfo=timezone.utc)
    c_str = base_dt.strftime("D:%Y%m%d%H%M%SZ")
    producer = CLEAN_PRODUCERS[int(rng.integers(0, len(CLEAN_PRODUCERS)))]
    creator = producer
    m_dt = base_dt + timedelta(minutes=int(rng.integers(1, 60)))

    page = doc.new_page()
    # Header + body in consistent font family (bold + regular allowed)
    page.insert_text((72, 72), f"{company} - Certificate of Completion", fontname="hebo", fontsize=15)
    page.insert_text((72, 108), "Name: ", fontname="hebo", fontsize=12)
    page.insert_text((116, 108), student, fontname="helv", fontsize=12)
    page.insert_text((72, 134), "Role: Software Engineering Intern", fontname="helv", fontsize=12)

    if variant == "clean_native":
        page.insert_text((72, 160), f"Stipend: INR {stipend:,} per month", fontname="helv", fontsize=12)
        if rng.random() < 0.3:
            doc.new_page().insert_text((72, 72), "Appendix: Evaluation Notes", fontname="helv", fontsize=11)
        doc.set_metadata({"producer": producer, "creator": creator, "creationDate": c_str, "modDate": m_dt.strftime("D:%Y%m%d%H%M%SZ")})
        return doc.tobytes(), 0

    if variant == "clean_scanned_pdf":
        # Render certificate to image with slight scan noise/JPEG compression, embed into PDF
        img = Image.new("RGB", (600, 400), (int(rng.integers(242, 256)), int(rng.integers(242, 256)), int(rng.integers(242, 256))))
        draw = ImageDraw.Draw(img)
        draw.text((40, 40), f"{company} INTERNSHIP CERTIFICATE", fill=(20, 20, 20))
        draw.text((40, 90), f"Student: {student}", fill=(25, 25, 25))
        draw.text((40, 140), f"Stipend: INR {stipend:,}", fill=(25, 25, 25))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=int(rng.integers(75, 93)))
        page.insert_image(pymupdf.Rect(50, 180, 520, 480), stream=buf.getvalue())
        doc.set_metadata({"producer": "ScanSnap Manager", "creator": "Scanner", "creationDate": c_str, "modDate": m_dt.strftime("D:%Y%m%d%H%M%SZ")})
        return doc.tobytes(), 0

    if variant == "hard_neg_compressed":
        # Benign PDF re-exported via iLovePDF / SmallPDF shortly after creation, clean spans
        editor = ["iLovePDF", "Smallpdf", "PDF24 Creator"][int(rng.integers(0, 3))]
        page.insert_text((72, 160), f"Stipend: INR {stipend:,} per month", fontname="helv", fontsize=12)
        m_dt = base_dt + timedelta(hours=int(rng.integers(1, 12)))
        doc.set_metadata({"producer": editor, "creator": producer, "creationDate": c_str, "modDate": m_dt.strftime("D:%Y%m%d%H%M%SZ")})
        # Label as 0 (hard negative: compression tool without layout tampering) ~65% of the time,
        # or only metadata suspicious without layout tamper -> keeps calibration moderate!
        return doc.tobytes(), 0

    if variant == "tamper_font_mismatch":
        page.insert_text((72, 160), "Stipend: ", fontname="helv", fontsize=12)
        alt_font = ["tiro", "cour"][int(rng.integers(0, 2))]
        alt_size = float(rng.choice([14.5, 15.0, 16.0]))
        page.insert_text((130, 160), f"INR {stipend + 35000:,}", fontname=alt_font, fontsize=alt_size)
        if rng.random() < 0.5:
            m_dt = base_dt + timedelta(days=int(rng.integers(3, 30)))
        doc.set_metadata({"producer": producer, "creator": creator, "creationDate": c_str, "modDate": m_dt.strftime("D:%Y%m%d%H%M%SZ")})
        return doc.tobytes(), 1

    if variant == "tamper_whiteout":
        page.insert_text((72, 160), f"Stipend: INR {stipend:,} per month", fontname="helv", fontsize=12)
        page.draw_rect(pymupdf.Rect(120, 146, 230, 165), fill=(1, 1, 1), color=(1, 1, 1))
        if rng.random() < 0.4:
            page.draw_rect(pymupdf.Rect(110, 96, 210, 114), fill=(0.98, 0.98, 0.98), color=None)
        doc.set_metadata({"producer": producer, "creator": creator, "creationDate": c_str, "modDate": m_dt.strftime("D:%Y%m%d%H%M%SZ")})
        return doc.tobytes(), 1

    if variant == "tamper_metadata_date":
        editor = SUSPICIOUS_PDF_EDITORS[int(rng.integers(0, len(SUSPICIOUS_PDF_EDITORS)))]
        page.insert_text((72, 160), f"Stipend: INR {stipend:,} per month", fontname="helv", fontsize=12)
        if rng.random() < 0.2:
            m_dt = base_dt - timedelta(days=int(rng.integers(2, 20)))
        else:
            m_dt = base_dt + timedelta(days=int(rng.integers(8, 90)))
        doc.set_metadata({"producer": editor.title(), "creator": "Adobe Photoshop", "creationDate": c_str, "modDate": m_dt.strftime("D:%Y%m%d%H%M%SZ")})
        raw = doc.tobytes()
        doc.close()
        if rng.random() < 0.5:
            raw += b"\n/Prev 128\n%%EOF\n%%EOF\n"
        return raw, 1

    # Multi-signal heavy tamper
    editor = ["Canva", "Adobe Photoshop", "iLovePDF", "Sejda PDF"][int(rng.integers(0, 4))]
    m_dt = base_dt + timedelta(days=int(rng.integers(10, 60)))
    page.insert_text((72, 160), "Stipend: ", fontname="helv", fontsize=12)
    page.insert_text((130, 160), f"INR {stipend + 50000:,}", fontname="tiro", fontsize=15.0)
    page.draw_rect(pymupdf.Rect(122, 145, 235, 167), fill=(1, 1, 1), color=(1, 1, 1))
    doc.set_metadata({"producer": editor, "creator": "Adobe Photoshop", "creationDate": c_str, "modDate": m_dt.strftime("D:%Y%m%d%H%M%SZ")})
    raw = doc.tobytes()
    doc.close()
    if rng.random() < 0.5:
        raw += b"\n/Prev 256\n%%EOF\n%%EOF\n"
    return raw, 1


def _synth_image(rng: np.random.Generator, variant: str) -> tuple[bytes, int]:
    """Generate a synthetic certificate/document image for clean or tampered variants."""
    h, w = 384, 512
    if variant == "clean_text_png":
        bg = int(rng.integers(240, 256))
        img = Image.new("RGB", (w, h), (bg, bg, bg))
        draw = ImageDraw.Draw(img)
        for i, line in enumerate([
            "CERTIFICATE OF INTERNSHIP",
            "Awarded to: Priya Sharma",
            "Role: Software Engineering Intern",
            f"Stipend: INR {int(rng.integers(15, 70)) * 1000:,}",
        ]):
            draw.text((40, 40 + i * 50), line, fill=(15, 15, 15))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue(), 0

    base = (
        float(rng.integers(105, 150))
        + float(rng.integers(12, 28)) * np.sin(np.linspace(0, 11, h))[:, None, None]
        + rng.normal(0, float(rng.uniform(4.0, 10.0)), (h, w, 3))
    ).clip(0, 255).astype(np.uint8)

    if variant == "clean_textured_jpeg":
        buf = io.BytesIO()
        q = int(rng.integers(72, 96))
        Image.fromarray(base).save(buf, format="JPEG", quality=q)
        return buf.getvalue(), 0

    if variant == "tamper_ela_splice":
        low_q = int(rng.integers(45, 68))
        low_buf = io.BytesIO()
        Image.fromarray(base).save(low_buf, format="JPEG", quality=low_q)
        low_buf.seek(0)
        spliced = np.asarray(Image.open(low_buf).convert("RGB")).copy()
        y0 = int(rng.integers(40, 220))
        x0 = int(rng.integers(40, 320))
        ph = int(rng.integers(56, 100))
        pw = int(rng.integers(80, 140))
        spliced[y0 : y0 + ph, x0 : x0 + pw] = rng.integers(
            0, 255, (ph, pw, 3), dtype=np.uint8
        )
        png_info = PngImagePlugin.PngInfo()
        if rng.random() < 0.6:
            png_info.add_text("Software", ["Adobe Photoshop CC", "GIMP 2.10", "Canva"][int(rng.integers(0, 3))])
        buf = io.BytesIO()
        Image.fromarray(spliced).save(buf, format="PNG", pnginfo=png_info)
        return buf.getvalue(), 1

    if variant == "tamper_blur_patch":
        blurred = base.copy()
        y0 = int(rng.integers(40, 220))
        x0 = int(rng.integers(40, 320))
        ph = int(rng.integers(64, 110))
        pw = int(rng.integers(80, 140))
        blurred[y0 : y0 + ph, x0 : x0 + pw] = cv2.GaussianBlur(
            base[y0 : y0 + ph, x0 : x0 + pw], (17, 17), float(rng.uniform(4.5, 8.0))
        )
        buf = io.BytesIO()
        Image.fromarray(blurred).save(buf, format="JPEG", quality=int(rng.integers(85, 95)))
        return buf.getvalue(), 1

    # tamper_software_only or multi-signal image
    pil_img = Image.fromarray(base).filter(ImageFilter.SHARPEN)
    png_info = PngImagePlugin.PngInfo()
    png_info.add_text(
        "Software",
        ["Adobe Photoshop 2025", "Pixlr E", "Picsart", "Canva"][int(rng.integers(0, 4))],
    )
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG", pnginfo=png_info)
    return buf.getvalue(), 1


def compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for idx in range(n_bins):
        lo, hi = bins[idx], bins[idx + 1]
        if idx == n_bins - 1:
            mask = (y_prob >= lo) & (y_prob <= hi)
        else:
            mask = (y_prob >= lo) & (y_prob < hi)
        if np.any(mask):
            acc = float(np.mean(y_true[mask]))
            conf = float(np.mean(y_prob[mask]))
            ece += (float(np.sum(mask)) / n) * abs(acc - conf)
    return round(ece, 6)


def try_load_aiforge_images(max_samples: int = 400) -> tuple[list[list[float]], list[int], list[str], dict[str, Any]]:
    """Attempt to pull real image forgery samples from Scam-AI/AIForge-Doc-v1."""
    status: dict[str, Any] = {
        "dataset": "Scam-AI/AIForge-Doc-v1",
        "attempted": True,
        "loaded_samples": 0,
        "fallback_used": False,
        "reason": "",
    }
    try:
        from datasets import load_dataset

        ds = load_dataset("Scam-AI/AIForge-Doc-v1", split="train", streaming=True)
        feats: list[list[float]] = []
        lbls: list[int] = []
        strata: list[str] = []
        for idx, row in enumerate(ds):
            if idx >= max_samples:
                break
            img = row.get("image")
            raw_label = row.get("label", row.get("is_tampered", 0))
            if img is None:
                continue
            buf = io.BytesIO()
            img.convert("RGB").save(buf, format="PNG")
            feats.append(extract_forensic_features(buf.getvalue(), "image/png"))
            lbls.append(1 if int(raw_label) > 0 else 0)
            strata.append("aiforge_real")
        status["loaded_samples"] = len(feats)
        status["reason"] = "ok"
        return feats, lbls, strata, status
    except Exception as exc:
        status["fallback_used"] = True
        status["reason"] = f"{type(exc).__name__}: {exc}"
        print(f"[tamper] Scam-AI/AIForge-Doc-v1 unavailable ({status['reason']}); using programmatic PDF+image generator.")
        return [], [], [], status


def build_dataset(seed: int = 42, samples_per_group: int = 240) -> tuple[np.ndarray, np.ndarray, list[str], dict[str, Any]]:
    rng = np.random.default_rng(seed)
    pdf_variants = [
        ("clean_native", samples_per_group * 2),
        ("clean_scanned_pdf", samples_per_group),
        ("hard_neg_compressed", samples_per_group // 2),
        ("tamper_font_mismatch", samples_per_group),
        ("tamper_whiteout", samples_per_group),
        ("tamper_metadata_date", samples_per_group // 2),
        ("tamper_multi_pdf", samples_per_group),
    ]
    img_variants = [
        ("clean_text_png", samples_per_group),
        ("clean_textured_jpeg", samples_per_group),
        ("tamper_ela_splice", samples_per_group),
        ("tamper_blur_patch", samples_per_group),
        ("tamper_software_img", samples_per_group // 2),
    ]

    features: list[list[float]] = []
    labels: list[int] = []
    strata: list[str] = []

    for variant, count in pdf_variants:
        for _ in range(count):
            raw, label = _synth_pdf(rng, variant)
            vec = extract_forensic_features(raw, "application/pdf")
            features.append(vec)
            labels.append(label)
            strata.append(variant)

    for variant, count in img_variants:
        for _ in range(count):
            raw, label = _synth_image(rng, variant)
            mime = "image/jpeg" if "jpeg" in variant or "blur" in variant else "image/png"
            vec = extract_forensic_features(raw, mime)
            features.append(vec)
            labels.append(label)
            strata.append(variant)

    hf_feats, hf_labels, hf_strata, aiforge_status = try_load_aiforge_images()
    features.extend(hf_feats)
    labels.extend(hf_labels)
    strata.extend(hf_strata)

    X = np.asarray(features, dtype=np.float32)
    y = np.asarray(labels, dtype=np.int64)
    dataset_sources = {
        "programmatic_pdf_and_image_samples": int(len(y) - len(hf_labels)),
        "huggingface_image_forgery": aiforge_status,
    }
    return X, y, strata, dataset_sources


def main() -> None:
    parser = argparse.ArgumentParser(description="Train document tamper classifier and export ONNX")
    parser.add_argument("--out-dir", type=Path, default=Path("/content/weights"))
    parser.add_argument("--report-path", type=Path, default=Path("/content/reports/tamper_metrics.json"))
    parser.add_argument("--samples-per-group", type=int, default=220)
    parser.add_argument("--seed", type=int, default=42)
    args, _ = parser.parse_known_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.report_path.parent.mkdir(parents=True, exist_ok=True)

    print("[tamper] Generating synthetic + augmented PDF/image forensic dataset...")
    X, y, strata, dataset_sources = build_dataset(seed=args.seed, samples_per_group=args.samples_per_group)
    print(f"[tamper] Dataset shape={X.shape}, positives={int(y.sum())}, negatives={int((1 - y).sum())}")

    # 70 / 15 / 15 stratified split
    X_train, X_temp, y_train, y_temp, s_train, s_temp = train_test_split(
        X, y, strata, test_size=0.30, random_state=args.seed, stratify=strata
    )
    X_val, X_test, y_val, y_test = train_test_split(
        X_temp, y_temp, test_size=0.50, random_state=args.seed, stratify=s_temp
    )

    candidates: dict[str, Any] = {
        "calibrated_hgb": CalibratedClassifierCV(
            HistGradientBoostingClassifier(
                max_iter=200,
                max_depth=6,
                learning_rate=0.06,
                l2_regularization=1.0,
                random_state=args.seed,
            ),
            method="sigmoid",
            cv=5,
        ),
        "calibrated_rf": CalibratedClassifierCV(
            RandomForestClassifier(
                n_estimators=180,
                max_depth=12,
                min_samples_leaf=3,
                random_state=args.seed,
                n_jobs=-1,
            ),
            method="sigmoid",
            cv=5,
        ),
    }

    best_name = ""
    best_model = None
    best_val_pr = -1.0
    for name, clf in candidates.items():
        clf.fit(X_train, y_train)
        val_probs = clf.predict_proba(X_val)[:, 1]
        val_pr = float(average_precision_score(y_val, val_probs))
        val_roc = float(roc_auc_score(y_val, val_probs))
        print(f"[tamper] Candidate {name}: val ROC-AUC={val_roc:.4f}, PR-AUC={val_pr:.4f}")
        if val_pr > best_val_pr:
            best_val_pr = val_pr
            best_name = name
            best_model = clf

    assert best_model is not None
    test_probs = best_model.predict_proba(X_test)[:, 1]
    test_preds = (test_probs >= 0.5).astype(np.int64)

    roc_auc = float(roc_auc_score(y_test, test_probs))
    pr_auc = float(average_precision_score(y_test, test_probs))
    macro_f1 = float(f1_score(y_test, test_preds, average="macro"))
    ece = compute_ece(y_test, test_probs, n_bins=10)

    print(
        f"[tamper] Selected={best_name} | Test ROC-AUC={roc_auc:.4f} | "
        f"PR-AUC={pr_auc:.4f} | Macro-F1={macro_f1:.4f} | ECE={ece:.4f}"
    )

    onnx_model = convert_sklearn(
        best_model,
        initial_types=[("features", FloatTensorType([None, len(FORENSIC_FEATURE_NAMES)]))],
        options={id(best_model): {"zipmap": False}},
        target_opset=15,
    )
    onnx_path = args.out_dir / "tamper_clf.onnx"
    onnx_path.write_bytes(onnx_model.SerializeToString())

    # Parity check against onnxruntime
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    input_name = sess.get_inputs()[0].name
    ort_out = sess.run(None, {input_name: X_test.astype(np.float32)})
    ort_probs = np.asarray(ort_out[1], dtype=np.float32)[:, 1]
    max_diff = float(np.max(np.abs(test_probs - ort_probs)))
    mean_diff = float(np.mean(np.abs(test_probs - ort_probs)))
    print(f"[tamper] ONNX parity: max_diff={max_diff:.6f}, mean_diff={mean_diff:.6f}, size_bytes={onnx_path.stat().st_size}")

    metrics = {
        "model_type": best_name,
        "feature_count": len(FORENSIC_FEATURE_NAMES),
        "feature_names": list(FORENSIC_FEATURE_NAMES),
        "dataset": {
            "total_samples": int(len(y)),
            "train_samples": int(len(y_train)),
            "val_samples": int(len(y_val)),
            "test_samples": int(len(y_test)),
            "positive_rate": round(float(np.mean(y)), 4),
            "sources": dataset_sources,
        },
        "test_metrics": {
            "roc_auc": round(roc_auc, 6),
            "pr_auc": round(pr_auc, 6),
            "macro_f1": round(macro_f1, 6),
            "ece": round(ece, 6),
        },
        "onnx_parity": {
            "max_abs_prob_diff": round(max_diff, 8),
            "mean_abs_prob_diff": round(mean_diff, 8),
            "model_size_bytes": int(onnx_path.stat().st_size),
        },
        "environment": {
            "platform": os.uname().sysname if hasattr(os, "uname") else "linux",
            "onnxruntime_version": ort.__version__,
        },
    }
    args.report_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"[tamper] Saved ONNX to {onnx_path} and metrics to {args.report_path}")


if __name__ == "__main__":
    main()
