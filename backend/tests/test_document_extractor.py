from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pymupdf
import pytest

from app.services.nlp.document_extractor import (
    ExtractedDocument,
    build_ocr_prompt_and_metadata,
    extract_document_content,
    extract_document_content_async,
    reset_ocr_engine,
)


def _make_pdf_bytes(pages_text: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=12)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def _make_settings(**overrides) -> SimpleNamespace:
    defaults = {
        "NLP_BACKEND": "local",
        "ENABLE_LOCAL_OCR": True,
        "NLP_MIN_OCR_CHARS": 40,
    }
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_extract_empty_document():
    res = extract_document_content(b"", "application/pdf", _make_settings())
    assert res.text == ""
    assert res.method == "empty"
    assert res.confidence == 0.0
    assert res.char_count == 0
    assert res.page_images == []


def test_extract_mock_backend_decodes_utf8_without_loading_ocr():
    mock_settings = _make_settings(NLP_BACKEND="mock")
    payload = b"Hackathon Winner Certificate - Alice Johnson"

    with patch("rapidocr_onnxruntime.RapidOCR") as mock_ocr:
        res = extract_document_content(payload, "application/pdf", mock_settings)

    mock_ocr.assert_not_called()
    assert res.method == "mock"
    assert res.text == "Hackathon Winner Certificate - Alice Johnson"
    assert res.char_count == len(res.text)
    assert res.confidence == 1.0


def test_extract_mock_backend_handles_binary_pdf_deterministically():
    mock_settings = _make_settings(NLP_BACKEND="mock")
    pdf_bytes = _make_pdf_bytes(["Real PDF text that should not invoke PyMuPDF in mock"])

    with patch("rapidocr_onnxruntime.RapidOCR") as mock_ocr:
        res = extract_document_content(pdf_bytes, "application/pdf", mock_settings)

    mock_ocr.assert_not_called()
    assert res.method == "mock"
    assert "Mock extracted application/pdf text" in res.text
    assert res.confidence == 1.0


def test_extract_disabled_local_ocr():
    disabled_settings = _make_settings(NLP_BACKEND="local", ENABLE_LOCAL_OCR=False)
    pdf_bytes = _make_pdf_bytes(["Some long native text inside a PDF document."])

    res = extract_document_content(pdf_bytes, "application/pdf", disabled_settings)
    assert res.method == "disabled"
    assert res.text == ""
    assert res.confidence == 0.0


def test_extract_native_pdf_with_pymupdf():
    local_settings = _make_settings(NLP_BACKEND="local", NLP_MIN_OCR_CHARS=40)
    expected_text = (
        "Certificate of Excellence awarded to Priya Sharma for Smart India Hackathon 2026."
    )
    pdf_bytes = _make_pdf_bytes([expected_text])

    with patch("rapidocr_onnxruntime.RapidOCR") as mock_ocr:
        res = extract_document_content(pdf_bytes, "application/pdf", local_settings)

    mock_ocr.assert_not_called()
    assert res.method == "pymupdf_native"
    assert expected_text in res.text
    assert res.confidence == 1.0
    assert res.page_count == 1
    assert res.char_count == len(res.text)
    assert res.page_images == []


def test_extract_native_pdf_with_page_images_bounded():
    local_settings = _make_settings(NLP_BACKEND="local", NLP_MIN_OCR_CHARS=20)
    pdf_bytes = _make_pdf_bytes(
        [
            "Page 1 with plenty of native text for extraction.",
            "Page 2 with plenty of native text for extraction.",
            "Page 3 with plenty of native text for extraction.",
            "Page 4 with plenty of native text for extraction.",
        ]
    )

    res = extract_document_content(
        pdf_bytes,
        "application/pdf",
        local_settings,
        include_page_images=True,
        max_pages=3,
    )

    assert res.method == "pymupdf_native"
    assert res.page_count == 4
    assert len(res.page_images) == 3
    assert all(img.startswith(b"\x89PNG") for img in res.page_images)


def test_extract_scanned_pdf_falls_back_to_rapidocr():
    reset_ocr_engine()
    local_settings = _make_settings(NLP_BACKEND="local", NLP_MIN_OCR_CHARS=40)
    # 4 blank/sparse pages (< 40 native chars) to verify max_pages=3 bounding
    pdf_bytes = _make_pdf_bytes(["", "", "", ""])

    fake_engine = MagicMock(
        side_effect=[
            (
                [
                    ([[0, 0], [10, 0], [10, 10], [0, 10]], "Offer Letter", 0.90),
                    ([[0, 20], [10, 20], [10, 30], [0, 30]], "Google India", 0.80),
                ],
                [0.1, 0.1, 0.1],
            ),
            (
                [([[0, 0], [10, 0], [10, 10], [0, 10]], "Stipend 50000", 0.70)],
                [0.1, 0.1, 0.1],
            ),
            (None, None),
        ]
    )

    with patch("rapidocr_onnxruntime.RapidOCR", return_value=fake_engine):
        res = extract_document_content(
            pdf_bytes, "application/pdf", local_settings, max_pages=3
        )

    assert fake_engine.call_count == 3
    assert res.method == "rapidocr_pdf"
    assert "Offer Letter" in res.text
    assert "Google India" in res.text
    assert "Stipend 50000" in res.text
    assert res.confidence == pytest.approx(0.8, abs=1e-4)
    assert res.page_count == 4
    assert len(res.page_images) == 3
    reset_ocr_engine()


def test_extract_image_runs_rapidocr_directly():
    reset_ocr_engine()
    local_settings = _make_settings(NLP_BACKEND="local")
    fake_png = b"\x89PNG\r\n\x1a\nfake-image-payload"

    fake_engine = MagicMock(
        return_value=(
            [
                ([[0, 0], [50, 0], [50, 20], [0, 20]], "ETHIndia Winner", 0.95),
                ([[0, 30], [50, 30], [50, 50], [0, 50]], "Devfolio", 0.85),
            ],
            [0.05, 0.01, 0.02],
        )
    )

    with patch("rapidocr_onnxruntime.RapidOCR", return_value=fake_engine):
        res = extract_document_content(
            fake_png, "image/png", local_settings, include_page_images=True
        )

    fake_engine.assert_called_once_with(fake_png)
    assert res.method == "rapidocr_image"
    assert "ETHIndia Winner" in res.text
    assert "Devfolio" in res.text
    assert res.confidence == pytest.approx(0.9, abs=1e-4)
    assert res.page_count == 1
    assert res.page_images == [fake_png]
    reset_ocr_engine()


@pytest.mark.asyncio
async def test_extract_document_content_async():
    local_settings = _make_settings(NLP_BACKEND="local", NLP_MIN_OCR_CHARS=20)
    text = "Async PDF extraction verification for Internship Offer Letter."
    pdf_bytes = _make_pdf_bytes([text])

    res = await extract_document_content_async(
        pdf_bytes, "application/pdf", local_settings
    )
    assert res.method == "pymupdf_native"
    assert text in res.text
    assert res.confidence == 1.0


def test_build_ocr_prompt_and_metadata_bounds_text():
    doc = ExtractedDocument(
        text="A" * 500,
        method="rapidocr_image",
        confidence=0.875,
        page_count=1,
        char_count=500,
    )
    section, meta = build_ocr_prompt_and_metadata(doc, max_chars=100)
    assert meta == {
        "ocr_char_count": 500,
        "ocr_confidence": 0.875,
        "ocr_method": "rapidocr_image",
    }
    assert "confidence=0.88" in section
    assert "A" * 100 in section
    assert "A" * 101 not in section
