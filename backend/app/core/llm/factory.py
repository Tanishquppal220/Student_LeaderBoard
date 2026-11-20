import logging
from typing import Optional

from app.core.config import settings
from app.core.llm.base import BaseLLMClient
from app.core.llm.bedrock_provider import BedrockLLMProvider
from app.core.llm.mock_provider import MockLLMProvider
from app.core.llm.openai_provider import OpenAICompatibleProvider

logger = logging.getLogger(__name__)

_active_client: Optional[BaseLLMClient] = None


def get_llm_client() -> BaseLLMClient:
    """
    Returns the configured singleton LLM client based on settings.LLM_PROVIDER.
    Providers:
      - 'bedrock': AWS Bedrock Converse API (Claude, Mistral, Llama, Amazon Nova)
      - 'ollama' | 'openai_compatible': Local Ollama (Qwen, Gemma), vLLM, Groq, DeepSeek
      - 'mock': Hermetic offline deterministic provider
    """
    global _active_client
    if _active_client is not None:
        return _active_client

    provider_name = (settings.LLM_PROVIDER or "bedrock").lower().strip()

    if provider_name == "mock":
        _active_client = MockLLMProvider()
    elif provider_name in ("ollama", "openai_compatible", "openai", "vllm"):
        _active_client = OpenAICompatibleProvider()
    else:
        _active_client = BedrockLLMProvider()

    logger.info("Initialized LLM Gateway with provider: '%s'", provider_name)
    return _active_client


def reset_llm_client() -> None:
    """Reset the singleton instance (useful in test suites)."""
    global _active_client
    _active_client = None
