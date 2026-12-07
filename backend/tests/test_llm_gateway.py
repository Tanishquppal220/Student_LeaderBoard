from unittest.mock import AsyncMock, MagicMock, patch

import pymupdf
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


@pytest.mark.asyncio
async def test_openai_provider_pdf_multimodal_uses_text_and_png_not_pdf_data_url():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "AWS Certified Solutions Architect - Recipient: Jane Doe - ID: AWS-12345",
        fontsize=12,
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    captured: dict = {}

    async def fake_post(url, json=None, headers=None):
        captured["url"] = url
        captured["payload"] = json
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"tier": 1, "score_awarded": 38.0, "confidence_score": 0.95}'
                        )
                    }
                }
            ]
        }
        return resp

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = False
    mock_client.post.side_effect = fake_post

    provider = OpenAICompatibleProvider()
    with (
        patch.object(settings, "NLP_BACKEND", "local"),
        patch.object(settings, "ENABLE_LOCAL_OCR", True),
        patch.object(settings, "NLP_MIN_OCR_CHARS", 20),
        patch(
            "app.core.llm.openai_provider.httpx.AsyncClient",
            return_value=mock_client,
        ),
    ):
        result = await provider.generate_multimodal_json(
            prompt="Evaluate this certificate",
            system_prompt="You are an auditor.",
            document_bytes=pdf_bytes,
            mime_type="application/pdf",
        )

    assert result["tier"] == 1
    user_msg = next(m for m in captured["payload"]["messages"] if m["role"] == "user")
    content = user_msg["content"]
    text_parts = [part["text"] for part in content if part["type"] == "text"]
    image_urls = [
        part["image_url"]["url"] for part in content if part["type"] == "image_url"
    ]

    assert len(text_parts) == 1
    assert "AWS Certified Solutions Architect" in text_parts[0]
    assert len(image_urls) == 1
    assert image_urls[0].startswith("data:image/png;base64,")
    assert all(not url.startswith("data:application/pdf") for url in image_urls)


@pytest.mark.asyncio
async def test_openai_provider_pdf_multimodal_in_mock_nlp_mode_never_sends_pdf_url():
    captured: dict = {}

    async def fake_post(url, json=None, headers=None):
        captured["payload"] = json
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        resp.json.return_value = {
            "choices": [{"message": {"content": '{"tier": 2, "score_awarded": 30.0}'}}]
        }
        return resp

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = False
    mock_client.post.side_effect = fake_post

    provider = OpenAICompatibleProvider()
    with (
        patch.object(settings, "NLP_BACKEND", "mock"),
        patch(
            "app.core.llm.openai_provider.httpx.AsyncClient",
            return_value=mock_client,
        ),
    ):
        result = await provider.generate_multimodal_json(
            prompt="Evaluate PDF",
            document_bytes=b"Mock Certificate Text for Alice",
            mime_type="application/pdf",
        )

    assert result["tier"] == 2
    user_msg = captured["payload"]["messages"][-1]
    text_parts = [p["text"] for p in user_msg["content"] if p["type"] == "text"]
    image_parts = [p for p in user_msg["content"] if p["type"] == "image_url"]
    assert "Mock Certificate Text for Alice" in text_parts[0]
    assert image_parts == []


@pytest.mark.asyncio
async def test_openai_provider_image_multimodal_preserves_image_data_url():
    captured: dict = {}

    async def fake_post(url, json=None, headers=None):
        captured["payload"] = json
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        resp.json.return_value = {
            "choices": [{"message": {"content": '{"tier": 2, "score_awarded": 30.0}'}}]
        }
        return resp

    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = False
    mock_client.post.side_effect = fake_post

    provider = OpenAICompatibleProvider()
    with patch(
        "app.core.llm.openai_provider.httpx.AsyncClient", return_value=mock_client
    ):
        result = await provider.generate_multimodal_json(
            prompt="Evaluate image cert",
            document_bytes=b"\x89PNG\r\n\x1a\nfake-png",
            mime_type="image/png",
        )

    assert result["tier"] == 2
    user_msg = captured["payload"]["messages"][-1]
    image_parts = [p for p in user_msg["content"] if p["type"] == "image_url"]
    assert len(image_parts) == 1
    assert image_parts[0]["image_url"]["url"].startswith("data:image/png;base64,")
