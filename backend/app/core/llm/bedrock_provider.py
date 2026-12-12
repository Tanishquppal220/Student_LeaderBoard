import asyncio
import logging
from typing import Any, Dict, List

import boto3
from botocore.config import Config

from app.core.config import settings
from app.core.llm.base import BaseLLMClient, LLMProviderError
from app.core.llm.parser import extract_json_payload

logger = logging.getLogger(__name__)


class BedrockLLMProvider(BaseLLMClient):
    """
    AWS Bedrock Runtime provider using the Converse API.
    Supports Anthropic Claude Haiku/Sonnet, Mistral Large, Meta Llama, and Amazon Nova.
    """

    def __init__(self):
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client

        if not (settings.AWS_ACCESS_KEY_ID and settings.AWS_SECRET_ACCESS_KEY):
            raise LLMProviderError(
                "AWS Bedrock credentials (AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY) are not configured.",
                provider="bedrock",
                error_type="not_configured",
            )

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
            logger.error("Failed to initialize AWS Bedrock client: %s", exc)
            raise LLMProviderError(
                f"Failed to initialize AWS Bedrock client: {exc}",
                provider="bedrock",
                error_type="client_init_error",
            ) from exc

    def _resolve_model_id(self, model_role: str) -> str:
        if model_role == "doc":
            return settings.LLM_DOC_MODEL or settings.BEDROCK_DOC_MODEL_ID
        return settings.LLM_REPO_MODEL or settings.BEDROCK_REPO_MODEL_ID

    async def _invoke_converse(
        self,
        content_items: List[Dict[str, Any]],
        system_prompt: str,
        model_role: str,
    ) -> Dict[str, Any]:
        client = self._get_client()
        model_id = self._resolve_model_id(model_role)
        kwargs: Dict[str, Any] = {
            "modelId": model_id,
            "messages": [{"role": "user", "content": content_items}],
            "inferenceConfig": {
                "temperature": settings.LLM_TEMPERATURE,
                "maxTokens": settings.LLM_MAX_TOKENS,
            },
        }
        if system_prompt:
            kwargs["system"] = [{"text": system_prompt}]

        try:
            response = await asyncio.to_thread(client.converse, **kwargs)
            output_msg = response.get("output", {}).get("message", {})
            content_blocks = output_msg.get("content", [])
            raw_text = content_blocks[0].get("text", "") if content_blocks else ""
            return extract_json_payload(raw_text)
        except LLMProviderError:
            raise
        except Exception as exc:
            logger.error(
                "AWS Bedrock converse call failed (model=%s): %s",
                model_id,
                exc,
                exc_info=True,
            )
            raise LLMProviderError(
                f"AWS Bedrock call failed for model '{model_id}': {exc}",
                provider="bedrock",
                model=model_id,
                error_type=type(exc).__name__,
            ) from exc

    async def generate_json(
        self,
        prompt: str,
        system_prompt: str = "",
        model_role: str = "repo",
    ) -> Dict[str, Any]:
        return await self._invoke_converse([{"text": prompt}], system_prompt, model_role)

    async def generate_multimodal_json(
        self,
        prompt: str,
        system_prompt: str = "",
        document_bytes: bytes = b"",
        mime_type: str = "application/pdf",
        model_role: str = "doc",
    ) -> Dict[str, Any]:
        if not document_bytes:
            raise LLMProviderError(
                "Cannot run multimodal evaluation without document bytes.",
                provider="bedrock",
                model=self._resolve_model_id(model_role),
                error_type="empty_document",
            )

        content_items: List[Dict[str, Any]] = []
        lower_mime = (mime_type or "application/pdf").lower()
        if "pdf" in lower_mime:
            content_items.append(
                {
                    "document": {
                        "format": "pdf",
                        "name": "achievement_proof",
                        "source": {"bytes": document_bytes},
                    }
                }
            )
        elif "png" in lower_mime or "jpeg" in lower_mime or "jpg" in lower_mime:
            img_format = "png" if "png" in lower_mime else "jpeg"
            content_items.append(
                {
                    "image": {
                        "format": img_format,
                        "source": {"bytes": document_bytes},
                    }
                }
            )

        content_items.append({"text": prompt})
        return await self._invoke_converse(content_items, system_prompt, model_role)
