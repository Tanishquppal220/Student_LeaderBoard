from unittest.mock import patch

import pymupdf
import pytest

from app.core.config import settings
from app.core.llm.mock_provider import MockLLMProvider
from app.models.achievements import Hackathon
from app.models.user import StudentProfile
from app.services.evaluators.hackathon_evaluator import HackathonEvaluator


@pytest.mark.asyncio
async def test_hackathon_evaluator_standard():
    evaluator = HackathonEvaluator()
    hack = Hackathon(
        name="Smart India Hackathon",
        organizer="Ministry of Education, Govt of India",
        year=2026,
        position="1st",
        prize_amount=100000.0,
    )
    profile = StudentProfile(name="Mock Student")

    result = await evaluator.evaluate(hack, profile)
    assert result.tier >= 1 and result.tier <= 4
    assert result.score_awarded >= 8.0 and result.score_awarded <= 50.0
    assert result.fraud_flag is False


@pytest.mark.asyncio
async def test_hackathon_evaluator_podium_placement():
    evaluator = HackathonEvaluator()
    hack = Hackathon(
        name="ETHIndia",
        organizer="Devfolio",
        year=2026,
        position="Winner",
    )
    profile = StudentProfile(name="Mock Student")

    custom_mock = {
        "student_name": "Mock Student",
        "event_name": "ETHIndia",
        "position": "1st",
        "tier": 1,
        "tier_label": "Tier 1: National Premier Hackathon Winner",
        "score_awarded": 48.0,
        "confidence_score": 0.98,
        "fraud_flag": False,
        "justification": "Premier national hackathon winner.",
    }

    with patch(
        "app.services.evaluators.hackathon_evaluator.get_llm_client",
        return_value=MockLLMProvider(custom_mock),
    ):
        result = await evaluator.evaluate(hack, profile)
        assert result.tier == 1
        assert result.score_awarded == 48.0
        assert result.confidence_score == 0.98
        assert result.extracted_metadata == {}


@pytest.mark.asyncio
async def test_hackathon_evaluator_extracts_pdf_ocr_into_prompt_and_metadata(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page()
    pdf_text = (
        "Certificate of Winning: Smart India Hackathon 2026 - "
        "Awarded to Mock Student for 1st Place National Finals."
    )
    page.insert_textbox(pymupdf.Rect(72, 72, 540, 720), pdf_text, fontsize=12)
    pdf_path = tmp_path / "hackathon_proof.pdf"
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

    evaluator = HackathonEvaluator()
    hack = Hackathon(
        name="Smart India Hackathon",
        organizer="Ministry of Education",
        year=2026,
        position="1st",
        document_path="hackathon_proof.pdf",
        document_mime_type="application/pdf",
    )
    profile = StudentProfile(name="Mock Student")

    custom_mock = {
        "student_name": "Mock Student",
        "event_name": "Smart India Hackathon",
        "position": "1st",
        "tier": 1,
        "tier_label": "Tier 1: National Premier",
        "score_awarded": 47.0,
        "confidence_score": 0.96,
        "fraud_flag": False,
        "justification": "Verified national hackathon winner.",
    }

    with (
        patch.object(settings, "UPLOAD_DIR", tmp_path),
        patch.object(settings, "NLP_BACKEND", "local"),
        patch.object(settings, "ENABLE_LOCAL_OCR", True),
        patch.object(settings, "NLP_MIN_OCR_CHARS", 20),
        patch(
            "app.services.evaluators.hackathon_evaluator.get_llm_client",
            return_value=CapturingMockProvider(custom_mock),
        ),
    ):
        result = await evaluator.evaluate(hack, profile)

    assert "Smart India Hackathon 2026" in captured["prompt"]
    assert "confidence=1.00" in captured["prompt"]
    assert result.extracted_metadata["ocr_method"] == "pymupdf_native"
    assert result.extracted_metadata["ocr_confidence"] == 1.0
    assert result.extracted_metadata["ocr_char_count"] >= len(pdf_text)
