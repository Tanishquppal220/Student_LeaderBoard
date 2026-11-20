from unittest.mock import patch

import pytest

from app.core.config import settings
from app.core.llm.bedrock_provider import BedrockLLMProvider
from app.core.llm.factory import get_llm_client, reset_llm_client
from app.core.llm.mock_provider import MockLLMProvider
from app.core.llm.openai_provider import OpenAICompatibleProvider
from app.core.llm.parser import extract_json_payload


def test_extract_json_clean():
    raw = '{"tier": 4, "score_awarded": 38.0, "confidence_score": 0.95}'
    res = extract_json_payload(raw)
    assert res["tier"] == 4
    assert res["score_awarded"] == 38.0


def test_extract_json_with_markdown_fences():
    raw = """
    ```json
    {
      "tier": 2,
      "score_awarded": 15.0,
      "fraud_flag": false
    }
    ```
    """
    res = extract_json_payload(raw)
    assert res["tier"] == 2
    assert res["score_awarded"] == 15.0


def test_extract_json_with_conversational_preamble_and_trailing():
    raw = """
    Certainly! Based on your 5-tier evaluation rubric, here is the structured output:
    {
      "tier": 5,
      "score_awarded": 48.0,
      "justification": "Distributed SaaS application with Kafka and Redis."
    }
    Hope this helps your leaderboard grading!
    """
    res = extract_json_payload(raw)
    assert res["tier"] == 5
    assert res["score_awarded"] == 48.0
    assert "Distributed" in res["justification"]


def test_extract_json_fixes_trailing_comma():
    raw = '{"tier": 3, "score": 25.0,}'
    res = extract_json_payload(raw)
    assert res["tier"] == 3


def test_extract_json_invalid_raises():
    with pytest.raises(ValueError, match="Could not parse valid JSON"):
        extract_json_payload("There is no json object here at all.")


@pytest.mark.asyncio
async def test_mock_llm_provider_generation():
    provider = MockLLMProvider()
    res = await provider.generate_json("Evaluate this repo")
    assert "tier" in res
    assert "score_awarded" in res
    assert res["score_awarded"] > 0

    doc_res = await provider.generate_multimodal_json(
        "Evaluate cert", document_bytes=b"%PDF-1.4 test"
    )
    assert "credential_id" in doc_res
    assert "recipient_name" in doc_res


def test_factory_provider_dispatch():
    reset_llm_client()
    with patch.object(settings, "LLM_PROVIDER", "mock"):
        client = get_llm_client()
        assert isinstance(client, MockLLMProvider)

    reset_llm_client()
    with patch.object(settings, "LLM_PROVIDER", "ollama"):
        client = get_llm_client()
        assert isinstance(client, OpenAICompatibleProvider)

    reset_llm_client()
    with patch.object(settings, "LLM_PROVIDER", "bedrock"):
        client = get_llm_client()
        assert isinstance(client, BedrockLLMProvider)
    reset_llm_client()
