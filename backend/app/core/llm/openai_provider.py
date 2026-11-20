import base64
import logging
from typing import Any, Dict

import httpx

from app.core.config import settings
from app.core.llm.base import BaseLLMClient
from app.core.llm.mock_provider import MockLLMProvider
from app.core.llm.parser import extract_json_payload

logger = logging.getLogger(__name__)


class OpenAICompatibleProvider(BaseLLMClient):
    """
    OpenAI-compatible HTTP provider.
    Supports local Ollama (http://localhost:11434/v1), vLLM, Groq, DeepSeek, and OpenAI.
    """

    def __init__(self):
        self._mock_fallback = MockLLMProvider()

    def _resolve_model_id(self, model_role: str) -> str:
        if model_role == "doc":
            return settings.LLM_DOC_MODEL
        return settings.LLM_REPO_MODEL

    async def generate_json(
        self,
        prompt: str,
        system_prompt: str = "",
        model_role: str = "repo",
    ) -> Dict[str, Any]:
        base_url = settings.LLM_BASE_URL.rstrip("/")
        endpoint = f"{base_url}/chat/completions"
        model_id = self._resolve_model_id(model_role)

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model_id,
            "messages": messages,
            "temperature": settings.LLM_TEMPERATURE,
            "max_tokens": settings.LLM_MAX_TOKENS,
        }

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.LLM_API_KEY}",
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                res = await client.post(endpoint, json=payload, headers=headers)
                res.raise_for_status()
                data = res.json()
                raw_text = (
                    data.get("choices", [{}])[0].get("message", {}).get("content", "")
                )
                return extract_json_payload(raw_text)
        except Exception as exc:
            logger.warning(
                "OpenAI/Ollama provider call to %s failed: %s. Using mock fallback.",
                endpoint,
                exc,
            )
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
        if not document_bytes:
            return await self._mock_fallback.generate_multimodal_json(
                prompt, system_prompt, document_bytes, mime_type, model_role
            )

        base_url = settings.LLM_BASE_URL.rstrip("/")
        endpoint = f"{base_url}/chat/completions"
        model_id = self._resolve_model_id(model_role)

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        b64_content = base64.b64encode(document_bytes).decode("utf-8")
        user_content = [
            {"type": "text", "text": prompt},
            {
                "type": "image_url",
                "image_url": {"url": f"data:{mime_type};base64,{b64_content}"},
            },
        ]
        messages.append({"role": "user", "content": user_content})

        payload = {
            "model": model_id,
            "messages": messages,
            "temperature": settings.LLM_TEMPERATURE,
            "max_tokens": settings.LLM_MAX_TOKENS,
        }

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.LLM_API_KEY}",
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                res = await client.post(endpoint, json=payload, headers=headers)
                res.raise_for_status()
                data = res.json()
                raw_text = (
                    data.get("choices", [{}])[0].get("message", {}).get("content", "")
                )
                return extract_json_payload(raw_text)
        except Exception as exc:
            logger.warning(
                "OpenAI/Ollama multimodal call to %s failed: %s. Using mock fallback.",
                endpoint,
                exc,
            )
            return await self._mock_fallback.generate_multimodal_json(
                prompt, system_prompt, document_bytes, mime_type, model_role
            )
