import logging
from typing import Any, Optional

import boto3
from botocore.config import Config

from app.core.config import settings

logger = logging.getLogger(__name__)

_bedrock_client: Optional[Any] = None


def is_bedrock_configured() -> bool:
    """Check if valid AWS Bedrock credentials are provided."""
    return bool(settings.AWS_ACCESS_KEY_ID and settings.AWS_SECRET_ACCESS_KEY)


def get_bedrock_client() -> Optional[Any]:
    """
    Retrieve or initialize the singleton AWS Bedrock Runtime client.
    Returns None if AWS credentials are not configured, signaling offline mock mode.
    """
    global _bedrock_client
    if not is_bedrock_configured():
        return None

    if _bedrock_client is None:
        try:
            _bedrock_client = boto3.client(
                "bedrock-runtime",
                region_name=settings.AWS_REGION,
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                config=Config(
                    retries={"max_attempts": 3, "mode": "adaptive"},
                    read_timeout=60,
                    connect_timeout=10,
                ),
            )
            logger.info(
                "AWS Bedrock client initialized successfully in region %s",
                settings.AWS_REGION,
            )
        except Exception as exc:
            logger.warning(
                "Failed to initialize AWS Bedrock client: %s. Falling back to mock mode.",
                exc,
            )
            return None

    return _bedrock_client


def invoke_bedrock_converse(
    model_id: str,
    messages: list,
    system_prompt: Optional[str] = None,
    mock_fallback_response: Optional[dict] = None,
) -> dict:
    """
    Invokes AWS Bedrock Converse API with graceful offline mock fallback.
    If credentials are missing or call fails, returns mock_fallback_response.
    """
    client = get_bedrock_client()
    if client is None:
        logger.debug(
            "Bedrock offline: Returning mock fallback response for model %s", model_id
        )
        return mock_fallback_response or {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "text": (
                                '{"tier": 3, "score_awarded": 25.0, "confidence": 0.92, '
                                '"fraud_flag": false, "justification": "Offline mock evaluation result.", '
                                '"actionable_tips": ["Add automated unit tests."]}'
                            )
                        }
                    ],
                }
            },
            "usage": {"inputTokens": 100, "outputTokens": 50},
        }

    kwargs: dict = {
        "modelId": model_id,
        "messages": messages,
    }
    if system_prompt:
        kwargs["system"] = [{"text": system_prompt}]

    try:
        return client.converse(**kwargs)
    except Exception as exc:
        logger.warning("Bedrock converse failed: %s. Using fallback response.", exc)
        return mock_fallback_response or {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [
                        {"text": '{"error": "Bedrock call failed", "fallback": true}'}
                    ],
                }
            }
        }
