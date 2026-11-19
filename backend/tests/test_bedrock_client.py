from unittest.mock import MagicMock, patch

from app.core.bedrock import (
    get_bedrock_client,
    invoke_bedrock_converse,
    is_bedrock_configured,
)
from app.core.config import settings


def test_is_bedrock_configured_false_when_empty():
    with (
        patch.object(settings, "AWS_ACCESS_KEY_ID", ""),
        patch.object(settings, "AWS_SECRET_ACCESS_KEY", ""),
    ):
        assert is_bedrock_configured() is False
        assert get_bedrock_client() is None


def test_invoke_bedrock_converse_offline_mock():
    with (
        patch.object(settings, "AWS_ACCESS_KEY_ID", ""),
        patch.object(settings, "AWS_SECRET_ACCESS_KEY", ""),
    ):
        res = invoke_bedrock_converse(
            model_id=settings.BEDROCK_REPO_MODEL_ID,
            messages=[{"role": "user", "content": [{"text": "Evaluate project"}]}],
        )
        assert "output" in res
        msg = res["output"]["message"]
        assert msg["role"] == "assistant"
        content_text = msg["content"][0]["text"]
        assert "score_awarded" in content_text
        assert "tier" in content_text


def test_invoke_bedrock_converse_custom_mock():
    custom_mock = {"status": "custom_mock_evaluated", "tier": 5}
    with (
        patch.object(settings, "AWS_ACCESS_KEY_ID", ""),
        patch.object(settings, "AWS_SECRET_ACCESS_KEY", ""),
    ):
        res = invoke_bedrock_converse(
            model_id="test-model",
            messages=[],
            mock_fallback_response=custom_mock,
        )
        assert res == custom_mock


def test_invoke_bedrock_converse_live_mocked():
    mock_boto = MagicMock()
    mock_boto.converse.return_value = {
        "output": {
            "message": {
                "role": "assistant",
                "content": [{"text": '{"tier": 4, "score_awarded": 38.0}'}],
            }
        }
    }
    with patch("app.core.bedrock.get_bedrock_client", return_value=mock_boto):
        res = invoke_bedrock_converse(
            model_id="test-model",
            messages=[{"role": "user", "content": [{"text": "Hello"}]}],
            system_prompt="You are a judge",
        )
        assert (
            res["output"]["message"]["content"][0]["text"]
            == '{"tier": 4, "score_awarded": 38.0}'
        )
        mock_boto.converse.assert_called_once()
