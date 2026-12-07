from unittest.mock import patch

import pymupdf
import pytest

from app.core.config import settings
from app.core.llm.mock_provider import MockLLMProvider
from app.models.achievements import Internship
from app.models.user import StudentProfile
from app.services.evaluators.internship_evaluator import InternshipEvaluator


@pytest.mark.asyncio
async def test_internship_evaluator_standard():
    evaluator = InternshipEvaluator()
    intern = Internship(
        company="Google",
        role="Software Engineering Intern",
        duration_months=3,
        stipend_monthly=50000.0,
    )
    profile = StudentProfile(name="Mock Student")

    result = await evaluator.evaluate(intern, profile)
    assert result.tier >= 1 and result.tier <= 4
    assert result.score_awarded >= 5.0 and result.score_awarded <= 50.0
    assert result.fraud_flag is False


@pytest.mark.asyncio
async def test_internship_evaluator_stipend_bonus():
    evaluator = InternshipEvaluator()
    intern = Internship(
        company="Tech Startup",
        role="Backend Intern",
        duration_months=2,
        stipend_monthly=25000.0,
    )
    profile = StudentProfile(name="Mock Student")

    custom_mock = {
        "student_name": "Mock Student",
        "company_name": "Tech Startup",
        "role_title": "Backend Intern",
        "tier": 2,
        "score_awarded": 30.0,
        "stipend_monthly": 25000.0,
        "confidence_score": 0.95,
        "fraud_flag": False,
        "justification": "Verified funded startup internship.",
    }

    with patch(
        "app.services.evaluators.internship_evaluator.get_llm_client",
        return_value=MockLLMProvider(custom_mock),
    ):
        result = await evaluator.evaluate(intern, profile)
        # Base 30.0 + 5.0 stipend bonus = 35.0
        assert result.score_awarded == 35.0


@pytest.mark.asyncio
async def test_internship_evaluator_identity_mismatch():
    evaluator = InternshipEvaluator()
    intern = Internship(
        company="Google",
        role="SWE Intern",
    )
    profile = StudentProfile(name="Different Person")

    custom_mock = {
        "student_name": "Original Candidate",
        "company_name": "Google",
        "tier": 1,
        "score_awarded": 45.0,
        "confidence_score": 0.95,
        "fraud_flag": False,
    }

    with patch(
        "app.services.evaluators.internship_evaluator.get_llm_client",
        return_value=MockLLMProvider(custom_mock),
    ):
        result = await evaluator.evaluate(intern, profile)
        assert result.fraud_flag is True
        assert result.score_awarded == 0.0
        assert "Identity Mismatch" in result.justification
        assert result.extracted_metadata == {}


@pytest.mark.asyncio
async def test_internship_evaluator_extracts_pdf_ocr_into_prompt_and_metadata(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    pdf_text = (
        "Official Internship Offer Letter: Google India - "
        "Mock Student - Software Engineering Intern - Stipend INR 60000/month."
    )
    page.insert_textbox(pymupdf.Rect(72, 72, 540, 720), pdf_text, fontsize=12)
    pdf_path = tmp_path / "offer_letter.pdf"
    pdf_path.write_bytes(doc.tobytes())
    doc.close()

    captured: dict = {}

    class CapturingMockProvider(MockLLMProvider):
        async def generate_multimodal_json(
            self,
            prompt: str,
            system_prompt: str = "",
            document_bytes: bytes = b"",
            mime_type: str = "application/pdf",
            model_role: str = "doc",
        ):
            captured["prompt"] = prompt
            return await super().generate_multimodal_json(
                prompt, system_prompt, document_bytes, mime_type, model_role
            )

    evaluator = InternshipEvaluator()
    intern = Internship(
        company="Google",
        role="Software Engineering Intern",
        duration_months=3,
        stipend_monthly=60000.0,
        document_path="offer_letter.pdf",
        document_mime_type="application/pdf",
    )
    profile = StudentProfile(name="Mock Student")

    custom_mock = {
        "student_name": "Mock Student",
        "company_name": "Google",
        "role_title": "Software Engineering Intern",
        "tier": 1,
        "score_awarded": 45.0,
        "stipend_monthly": 60000.0,
        "confidence_score": 0.96,
        "fraud_flag": False,
        "justification": "Verified FAANG internship offer letter.",
    }

    with (
        patch.object(settings, "UPLOAD_DIR", tmp_path),
        patch.object(settings, "NLP_BACKEND", "local"),
        patch.object(settings, "ENABLE_LOCAL_OCR", True),
        patch.object(settings, "NLP_MIN_OCR_CHARS", 20),
        patch(
            "app.services.evaluators.internship_evaluator.get_llm_client",
            return_value=CapturingMockProvider(custom_mock),
        ),
    ):
        result = await evaluator.evaluate(intern, profile)

    assert "Official Internship Offer Letter: Google India" in captured["prompt"]
    assert "confidence=1.00" in captured["prompt"]
    assert result.extracted_metadata["ocr_method"] == "pymupdf_native"
    assert result.extracted_metadata["ocr_confidence"] == 1.0
    assert result.extracted_metadata["ocr_char_count"] >= len(pdf_text)
