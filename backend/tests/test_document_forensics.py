import io
from types import SimpleNamespace

import cv2
import numpy as np
import pymupdf
import pytest
from PIL import Image, ImageDraw, PngImagePlugin

from app.core.config import settings
from app.services.nlp.document_forensics import (
    FORENSIC_FEATURE_NAMES,
    ForensicReport,
    analyze_document_forensics,
    analyze_document_forensics_async,
    extract_forensic_features,
    reset_tamper_onnx_session,
)


def _make_settings(**overrides) -> SimpleNamespace:
    defaults = {
        "NLP_BACKEND": "local",
        "ENABLE_ONNX_NLP": True,
        "NLP_WEIGHTS_DIR": settings.NLP_WEIGHTS_DIR,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


@pytest.fixture(autouse=True)
def _reset_tamper_session():
    reset_tamper_onnx_session()
    yield
    reset_tamper_onnx_session()


def _make_clean_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    doc.set_metadata(
        {
            "producer": "ReportLab PDF Library",
            "creator": "University Academic Portal",
            "creationDate": "D:20260301100000Z",
            "modDate": "D:20260301100500Z",
        }
    )
    page = doc.new_page()
    # Same font family (Helvetica + Helvetica-Bold) should NOT trigger mixed-font false positive
    page.insert_text((72, 72), "Certificate of Internship", fontname="hebo", fontsize=16)
    page.insert_text((72, 110), "Name: ", fontname="hebo", fontsize=12)
    page.insert_text((112, 110), "Priya Sharma", fontname="helv", fontsize=12)
    page.insert_text((72, 135), "Duration: May 2026 - July 2026", fontname="helv", fontsize=12)
    page.insert_text(
        (72, 160),
        "Verify at: https://portal.example.edu/verify/cert-123",
        fontname="helv",
        fontsize=11,
        color=(0, 0, 1),
    )
    page.insert_link(
        {
            "kind": pymupdf.LINK_URI,
            "from": pymupdf.Rect(130, 148, 360, 165),
            "uri": "https://portal.example.edu/verify/cert-123",
        }
    )
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_qr_png_bytes(payload: str, size: int = 240) -> bytes:
    encoder = cv2.QRCodeEncoder.create()
    qr_matrix = encoder.encode(payload)
    padded = cv2.copyMakeBorder(qr_matrix, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
    resized = cv2.resize(padded, (size, size), interpolation=cv2.INTER_NEAREST)
    img = Image.fromarray(resized, mode="L").convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_empty_document_returns_zero_risk():
    report = analyze_document_forensics(b"", "application/pdf", _make_settings())
    assert isinstance(report, ForensicReport)
    assert report.tamper_risk_score == 0.0
    assert report.forensic_flags == []
    assert report.metadata["empty"] is True


def test_mock_backend_returns_low_risk_quickly_unless_force_run():
    # Build a heavily tampered PDF that would score >= 0.75 under local backend
    doc = pymupdf.open()
    doc.set_metadata({"producer": "Canva", "creator": "Canva"})
    page = doc.new_page()
    page.insert_text((72, 100), "Stipend: ", fontname="helv", fontsize=12)
    page.insert_text((130, 100), "INR 95,000", fontname="tiro", fontsize=15)
    page.draw_rect(pymupdf.Rect(125, 84, 230, 106), fill=(1, 1, 1), color=(1, 1, 1))
    tampered_pdf = doc.tobytes()
    doc.close()

    mock_settings = _make_settings(NLP_BACKEND="mock")
    mock_report = analyze_document_forensics(tampered_pdf, "application/pdf", mock_settings)
    assert mock_report.tamper_risk_score == pytest.approx(0.05)
    assert mock_report.forensic_flags == []
    assert mock_report.metadata["backend"] == "mock"

    forced_report = analyze_document_forensics(
        tampered_pdf, "application/pdf", mock_settings, force_run=True
    )
    assert forced_report.tamper_risk_score >= 0.75
    assert "suspicious_pdf_editor:canva" in forced_report.forensic_flags
    assert forced_report.metadata["backend"] == "local"


def test_clean_pdf_scores_below_threshold_and_extracts_links():
    pdf_bytes = _make_clean_pdf_bytes()
    report = analyze_document_forensics(pdf_bytes, "application/pdf", _make_settings())

    assert report.tamper_risk_score < 0.25
    assert report.forensic_flags == []
    assert "https://portal.example.edu/verify/cert-123" in report.extracted_urls
    assert report.metadata["producer"] == "ReportLab PDF Library"
    assert report.metadata["mixed_font_line_count"] == 0
    assert report.metadata["whiteout_overlap_count"] == 0
    assert "LOW" in report.prompt_summary


def test_suspicious_pdf_producer_and_post_issuance_edit():
    doc = pymupdf.open()
    doc.set_metadata(
        {
            "producer": "iLovePDF",
            "creator": "Microsoft Word",
            "creationDate": "D:20260101090000Z",
            "modDate": "D:20260201120000Z",
        }
    )
    page = doc.new_page()
    page.insert_text((72, 72), "Internship Offer Letter for Alice", fontname="helv", fontsize=12)
    pdf_bytes = doc.tobytes()
    doc.close()

    # Single suspicious producer + large modDate delta (0.40 + 0.25 = 0.65 -> mild/medium band)
    report = analyze_document_forensics(pdf_bytes, "application/pdf", _make_settings())
    assert 0.40 <= report.tamper_risk_score <= 0.74
    assert "suspicious_pdf_editor:ilovepdf" in report.forensic_flags
    assert "pdf_large_post_issuance_edit" in report.forensic_flags
    assert report.metadata["mod_creation_delta_hours"] > 24.0 * 7


def test_pdf_incremental_revisions_detected():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Offer Letter", fontname="helv", fontsize=12)
    base_pdf = doc.tobytes()
    doc.close()

    # Simulate multiple incremental update trailers without a digital signature
    incremental_pdf = base_pdf + b"\n% incremental update\n/Prev 123\n%%EOF\n%%EOF\n"
    report = analyze_document_forensics(
        incremental_pdf, "application/pdf", _make_settings()
    )
    assert "pdf_incremental_revisions" in report.forensic_flags
    assert report.metadata["eof_count"] >= 3
    assert report.metadata["prev_count"] >= 1


def test_pdf_mild_whiteout_only_and_multi_signal_tampering():
    # Case 1: Single whiteout rectangle overlapping text -> mild/medium risk (0.40..0.74)
    doc_mild = pymupdf.open()
    page_mild = doc_mild.new_page()
    page_mild.insert_text((72, 100), "Stipend: INR 15,000 per month", fontname="helv", fontsize=12)
    page_mild.draw_rect(pymupdf.Rect(120, 86, 220, 104), fill=(1, 1, 1), color=(1, 1, 1))
    mild_pdf = doc_mild.tobytes()
    doc_mild.close()

    mild_report = analyze_document_forensics(mild_pdf, "application/pdf", _make_settings())
    assert 0.40 <= mild_report.tamper_risk_score <= 0.74
    assert "whiteout_rect_over_text" in mild_report.forensic_flags
    assert mild_report.metadata["whiteout_overlap_count"] >= 1
    assert "MEDIUM" in mild_report.prompt_summary

    # Case 2: Mismatched font-span + whiteout rect + suspicious PDF producer -> >= 0.75
    doc_high = pymupdf.open()
    doc_high.set_metadata(
        {
            "producer": "Canva",
            "creator": "Adobe Photoshop",
            "creationDate": "D:20260101100000Z",
            "modDate": "D:20260120100000Z",
        }
    )
    page_high = doc_high.new_page()
    page_high.insert_text((72, 100), "Stipend: ", fontname="helv", fontsize=12)
    page_high.insert_text((130, 100), "INR 85,000", fontname="tiro", fontsize=15)
    page_high.draw_rect(pymupdf.Rect(125, 84, 230, 106), fill=(1, 1, 1), color=(1, 1, 1))
    high_pdf = doc_high.tobytes()
    doc_high.close()

    high_report = analyze_document_forensics(high_pdf, "application/pdf", _make_settings())
    assert high_report.tamper_risk_score >= 0.75
    assert "suspicious_pdf_editor:canva" in high_report.forensic_flags
    assert "sensitive_line_font_anomaly" in high_report.forensic_flags
    assert "whiteout_rect_over_text" in high_report.forensic_flags
    assert "pdf_large_post_issuance_edit" in high_report.forensic_flags
    assert "HIGH" in high_report.prompt_summary


def test_qr_code_extraction_from_image_and_pdf():
    payload_img = "https://certs.example.org/verify/abc-999"
    qr_png = _make_qr_png_bytes(payload_img)

    img_report = analyze_document_forensics(qr_png, "image/png", _make_settings())
    assert payload_img in img_report.qr_payloads
    assert payload_img in img_report.extracted_urls
    assert img_report.tamper_risk_score < 0.25

    # Embed QR in PDF page 2, and put another QR on page 4 (beyond 3-page QR raster cap)
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((72, 72), "Certificate Page 1", fontname="helv", fontsize=12)
    p2 = doc.new_page()
    p2.insert_image(pymupdf.Rect(100, 100, 260, 260), stream=qr_png)
    p3 = doc.new_page()
    p3.insert_text((72, 72), "Appendix Page 3", fontname="helv", fontsize=12)
    p4 = doc.new_page()
    qr_page4 = _make_qr_png_bytes("https://ignored-page4.example.org/qr")
    p4.insert_image(pymupdf.Rect(100, 100, 260, 260), stream=qr_page4)
    pdf_with_qr = doc.tobytes()
    doc.close()

    pdf_report = analyze_document_forensics(
        pdf_with_qr, "application/pdf", _make_settings()
    )
    assert payload_img in pdf_report.qr_payloads
    assert payload_img in pdf_report.extracted_urls
    assert "https://ignored-page4.example.org/qr" not in pdf_report.qr_payloads


def test_clean_certificate_png_no_false_positive():
    img = Image.new("RGB", (600, 400), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    for idx, line in enumerate(
        [
            "CERTIFICATE OF INTERNSHIP COMPLETION",
            "Awarded to: Priya Sharma",
            "Role: Software Engineering Intern",
            "Duration: May 2026 - July 2026",
            "Stipend: INR 40,000 per month",
        ]
    ):
        draw.text((48, 48 + idx * 45), line, fill=(15, 15, 15))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    report = analyze_document_forensics(buf.getvalue(), "image/png", _make_settings())
    assert report.tamper_risk_score < 0.25
    assert report.forensic_flags == []


def test_clean_image_vs_pixel_ela_and_sharpness_outlier_image():
    rng = np.random.default_rng(7)
    clean_arr = (
        128
        + 20 * np.sin(np.linspace(0, 10, 384))[:, None, None]
        + rng.normal(0, 8, (384, 512, 3))
    ).clip(0, 255).astype(np.uint8)

    clean_buf = io.BytesIO()
    Image.fromarray(clean_arr).save(clean_buf, format="JPEG", quality=90)
    clean_report = analyze_document_forensics(
        clean_buf.getvalue(), "image/jpeg", _make_settings()
    )
    assert clean_report.tamper_risk_score < 0.25
    assert clean_report.forensic_flags == []

    # Create low-quality JPEG base, then splice an uncompressed noisy/sharp patch
    low_buf = io.BytesIO()
    Image.fromarray(clean_arr).save(low_buf, format="JPEG", quality=60)
    low_buf.seek(0)
    spliced = np.asarray(Image.open(low_buf).convert("RGB")).copy()
    spliced[100:180, 160:280] = rng.integers(0, 255, (80, 120, 3), dtype=np.uint8)

    # Save as PNG (preserving raw splice ELA residual) with suspicious Software metadata
    png_info = PngImagePlugin.PngInfo()
    png_info.add_text("Software", "Adobe Photoshop CC 2025")
    tampered_buf = io.BytesIO()
    Image.fromarray(spliced).save(tampered_buf, format="PNG", pnginfo=png_info)

    tampered_report = analyze_document_forensics(
        tampered_buf.getvalue(), "image/png", _make_settings()
    )
    assert "image_ela_anomaly" in tampered_report.forensic_flags
    assert "image_sharpness_outlier" in tampered_report.forensic_flags
    assert "suspicious_image_software:photoshop" in tampered_report.forensic_flags
    assert tampered_report.tamper_risk_score >= 0.75
    assert tampered_report.metadata["ela"]["outlier_ratio"] > 0.0
    assert tampered_report.metadata["ela"]["kurtosis"] > 0.0


def test_blurred_patch_triggers_sharpness_outlier():
    rng = np.random.default_rng(19)
    textured = (
        128
        + 25 * np.sin(np.linspace(0, 12, 384))[:, None, None]
        + rng.normal(0, 10, (384, 512, 3))
    ).clip(0, 255).astype(np.uint8)
    blurred = textured.copy()
    blurred[120:200, 180:280] = cv2.GaussianBlur(
        textured[120:200, 180:280], (17, 17), 6
    )

    buf = io.BytesIO()
    Image.fromarray(blurred).save(buf, format="JPEG", quality=92)
    report = analyze_document_forensics(buf.getvalue(), "image/jpeg", _make_settings())
    assert "image_sharpness_outlier" in report.forensic_flags
    assert report.metadata["sharpness"]["blur_outlier_ratio"] > 0.0


def test_corrupt_bytes_fail_safely():
    report = analyze_document_forensics(
        b"not-a-valid-pdf-stream", "application/pdf", _make_settings()
    )
    assert "forensic_parse_error" in report.forensic_flags
    assert 0.40 <= report.tamper_risk_score <= 0.75
    assert "error" in report.metadata


@pytest.mark.asyncio
async def test_analyze_document_forensics_async():
    pdf_bytes = _make_clean_pdf_bytes()
    report = await analyze_document_forensics_async(
        pdf_bytes, "application/pdf", _make_settings()
    )
    assert isinstance(report, ForensicReport)
    assert report.tamper_risk_score < 0.25
    assert "https://portal.example.edu/verify/cert-123" in report.extracted_urls


def test_extract_forensic_features_and_onnx_scorer_fallback(tmp_path):
    assert extract_forensic_features(b"", "application/pdf") == [0.0] * len(
        FORENSIC_FEATURE_NAMES
    )
    pdf_feats = extract_forensic_features(_make_clean_pdf_bytes(), "application/pdf")
    assert len(pdf_feats) == len(FORENSIC_FEATURE_NAMES)
    assert pdf_feats[0] == 1.0  # is_pdf
    assert pdf_feats[1] == 0.0  # is_image

    # Fallback to heuristic when ONNX disabled or weights missing
    disabled_report = analyze_document_forensics(
        _make_clean_pdf_bytes(),
        "application/pdf",
        _make_settings(ENABLE_ONNX_NLP=False),
    )
    assert disabled_report.metadata["forensic_scorer"] == "heuristic"

    missing_report = analyze_document_forensics(
        _make_clean_pdf_bytes(),
        "application/pdf",
        _make_settings(NLP_WEIGHTS_DIR=tmp_path),
    )
    assert missing_report.metadata["forensic_scorer"] == "heuristic"

    # Real ONNX smoke test when tamper_clf.onnx is present
    if (settings.NLP_WEIGHTS_DIR / "tamper_clf.onnx").is_file():
        onnx_clean = analyze_document_forensics(
            _make_clean_pdf_bytes(), "application/pdf", _make_settings()
        )
        assert onnx_clean.metadata["forensic_scorer"] == "onnx+heuristic"
        assert 0.0 <= onnx_clean.metadata["onnx_tamper_prob"] <= 1.0
        assert onnx_clean.tamper_risk_score < 0.25


def test_forensics_fallback_when_cv2_unavailable(monkeypatch):
    import app.services.nlp.document_forensics as df_mod

    monkeypatch.setattr(df_mod, "_get_cv2", lambda: None)

    pdf_report = analyze_document_forensics(
        _make_clean_pdf_bytes(), "application/pdf", _make_settings()
    )
    assert pdf_report.metadata["cv2_unavailable"] is True
    assert pdf_report.tamper_risk_score < 0.25
    assert "https://portal.example.edu/verify/cert-123" in pdf_report.extracted_urls

    # Image ELA + NumPy Laplacian sharpness still detect spliced/edited PNG without cv2
    rng = np.random.default_rng(7)
    clean_arr = (
        (
            128
            + 20 * np.sin(np.linspace(0, 10, 384))[:, None, None]
            + rng.normal(0, 8, (384, 512, 3))
        )
        .clip(0, 255)
        .astype(np.uint8)
    )
    low_buf = io.BytesIO()
    Image.fromarray(clean_arr).save(low_buf, format="JPEG", quality=60)
    low_buf.seek(0)
    spliced = np.asarray(Image.open(low_buf).convert("RGB")).copy()
    spliced[100:180, 160:280] = rng.integers(0, 255, (80, 120, 3), dtype=np.uint8)
    png_buf = io.BytesIO()
    Image.fromarray(spliced).save(png_buf, format="PNG")

    img_report = analyze_document_forensics(
        png_buf.getvalue(), "image/png", _make_settings()
    )
    assert img_report.metadata["cv2_unavailable"] is True
    assert "image_ela_anomaly" in img_report.forensic_flags
    assert "image_sharpness_outlier" in img_report.forensic_flags
    assert img_report.tamper_risk_score >= 0.40
