from unittest.mock import patch

import pytest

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
