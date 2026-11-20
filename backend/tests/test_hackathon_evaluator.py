from unittest.mock import patch

import pytest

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
