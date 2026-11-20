import logging
from typing import Any, Dict

import boto3
from botocore.config import Config

from app.core.config import settings
from app.core.llm.base import BaseLLMClient
from app.core.llm.mock_provider import MockLLMProvider
from app.core.llm.parser import extract_json_payload

logger = logging.getLogger(__name__)


class BedrockLLMProvider(BaseLLMClient):
    """
    AWS Bedrock Runtime provider using the Converse API.
    Supports Anthropic Claude Haiku/Sonnet, Mistral Large, Meta Llama, and Amazon Nova.
    """

    def __init__(self):
        self._client = None
        self._mock_fallback = MockLLMProvider()

    def _get_client(self):
        if self._client is not None:
            return self._client

        if not (settings.AWS_ACCESS_KEY_ID and settings.AWS_SECRET_ACCESS_KEY):
            logger.debug("Bedrock credentials absent; using mock fallback provider.")
            return None

        try:
            self._client = boto3.client(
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
            return self._client
        except Exception as exc:
            logger.warning("Failed to initialize AWS Bedrock client: %s", exc)
            return None

    def _resolve_model_id(self, model_role: str) -> str:
        if model_role == "doc":
            return settings.LLM_DOC_MODEL or settings.BEDROCK_DOC_MODEL_ID
        return settings.LLM_REPO_MODEL or settings.BEDROCK_REPO_MODEL_ID

    async def generate_json(
        self,
        prompt: str,
        system_prompt: str = "",
        model_role: str = "repo",
    ) -> Dict[str, Any]:
        client = self._get_client()
        if client is None:
            return await self._mock_fallback.generate_json(
                prompt, system_prompt, model_role
            )

        model_id = self._resolve_model_id(model_role)
        kwargs: Dict[str, Any] = {
            "modelId": model_id,
            "messages": [
                {
                    "role": "user",
                    "content": [{"text": prompt}],
                }
            ],
            "inferenceConfig": {
                "temperature": settings.LLM_TEMPERATURE,
                "maxTokens": settings.LLM_MAX_TOKENS,
            },
        }
        if system_prompt:
            kwargs["system"] = [{"text": system_prompt}]

        try:
            response = client.converse(**kwargs)
            output_msg = response.get("output", {}).get("message", {})
            content_blocks = output_msg.get("content", [])
            raw_text = content_blocks[0].get("text", "") if content_blocks else ""
            return extract_json_payload(raw_text)
        except Exception as exc:
            logger.warning("Bedrock converse failed: %s. Using mock fallback.", exc)
            return await self._mock_fallback.generate_json(
                prompt, system_prompt, model_role
            )

    async def generate_multimodal_json(
        self,
        prompt: str,
        system_prompt: str = "",
        document_bytes: bytes = b"",
        mime_type: str = "application/pdf",
        model_role: str = "doc",
    ) -> Dict[str, Any]:
        client = self._get_client()
        if client is None or not document_bytes:
            return await self._mock_fallback.generate_multimodal_json(
                prompt, system_prompt, document_bytes, mime_type, model_role
            )

        model_id = self._resolve_model_id(model_role)
        content_items = []

        # Determine document or image content block for Converse API
        if "pdf" in mime_type.lower():
            content_items.append(
                {
                    "document": {
                        "format": "pdf",
                        "name": "achievement_proof",
                        "source": {"bytes": document_bytes},
                    }
                }
            )
        elif (
            "png" in mime_type.lower()
            or "jpeg" in mime_type.lower()
            or "jpg" in mime_type.lower()
        ):
            img_format = "png" if "png" in mime_type.lower() else "jpeg"
            content_items.append(
                {
                    "image": {
                        "format": img_format,
                        "source": {"bytes": document_bytes},
                    }
                }
            )

        content_items.append({"text": prompt})

        kwargs: Dict[str, Any] = {
            "modelId": model_id,
            "messages": [
                {
                    "role": "user",
                    "content": content_items,
                }
            ],
            "inferenceConfig": {
                "temperature": settings.LLM_TEMPERATURE,
                "maxTokens": settings.LLM_MAX_TOKENS,
            },
        }
        if system_prompt:
            kwargs["system"] = [{"text": system_prompt}]

        try:
            response = client.converse(**kwargs)
            output_msg = response.get("output", {}).get("message", {})
            content_blocks = output_msg.get("content", [])
            raw_text = content_blocks[0].get("text", "") if content_blocks else ""
            return extract_json_payload(raw_text)
        except Exception as exc:
            logger.warning(
                "Bedrock multimodal converse failed: %s. Using mock fallback.", exc
            )
            return await self._mock_fallback.generate_multimodal_json(
                prompt, system_prompt, document_bytes, mime_type, model_role
            )
