from unittest.mock import patch

import pytest

from app.core.llm.mock_provider import MockLLMProvider
from app.models.achievements import Certification
from app.models.user import StudentProfile
from app.services.evaluators.certificate_evaluator import (
    CertificateEvaluator,
    calculate_name_similarity,
)


def test_calculate_name_similarity():
    assert calculate_name_similarity("John Doe", "John Doe") == 1.0
    assert calculate_name_similarity("John Doe", "Doe John") >= 0.95
    sim_alex = calculate_name_similarity("Alexander Smith", "Alex Smith")
    assert 0.65 <= sim_alex <= 0.85
    assert calculate_name_similarity("Alice Johnson", "Bob Miller") < 0.50
    assert calculate_name_similarity("", "Alice") == 0.0


@pytest.mark.asyncio
async def test_certificate_evaluator_standard():
    evaluator = CertificateEvaluator()
    cert = Certification(
        title="AWS Solutions Architect Associate",
        issuer="Amazon Web Services",
    )
    profile = StudentProfile(name="Mock Student")

    with patch(
        "app.services.evaluators.certificate_evaluator.get_llm_client",
        return_value=MockLLMProvider({"recipient_name": "Mock Student"}),
    ):
        result = await evaluator.evaluate(cert, profile)
        assert result.tier >= 1 and result.tier <= 5
        assert result.score_awarded > 0
        assert result.fraud_flag is False


@pytest.mark.asyncio
async def test_certificate_evaluator_identity_mismatch_fraud():
    evaluator = CertificateEvaluator()
    cert = Certification(
        title="AWS Solutions Architect",
        issuer="Amazon",
    )
    # Profile name does not match the certificate recipient name "Mock Student" returned by mock LLM
    profile = StudentProfile(name="Completely Different Person")

    with patch(
        "app.services.evaluators.certificate_evaluator.get_llm_client",
        return_value=MockLLMProvider({"recipient_name": "Mock Student"}),
    ):
        result = await evaluator.evaluate(cert, profile)
        assert result.fraud_flag is True
        assert result.score_awarded == 0.0
        assert "Identity Mismatch" in result.justification


@pytest.mark.asyncio
async def test_certificate_evaluator_minor_name_variation_needs_clarification():
    evaluator = CertificateEvaluator()
    cert = Certification(
        title="AWS Solutions Architect",
        issuer="Amazon",
    )
    custom_mock = {
        "recipient_name": "Alexander Smith",
        "issuing_organization": "Amazon Web Services",
        "credential_title": "AWS SAA",
        "credential_id": "12345",
        "tier": 1,
        "score_awarded": 38.0,
        "confidence_score": 0.95,
        "fraud_flag": False,
        "justification": "Verified credential.",
    }
    profile = StudentProfile(name="Alex Smith")

    with patch(
        "app.services.evaluators.certificate_evaluator.get_llm_client",
        return_value=MockLLMProvider(custom_mock),
    ):
        result = await evaluator.evaluate(cert, profile)
        assert result.clarification_prompt is not None
        assert "Alexander Smith" in result.clarification_prompt
        assert "Alex Smith" in result.clarification_prompt
