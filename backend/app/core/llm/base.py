from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseLLMClient(ABC):
    """Abstract interface for model-agnostic LLM providers."""

    @abstractmethod
    async def generate_json(
        self,
        prompt: str,
        system_prompt: str = "",
        model_role: str = "repo",
    ) -> Dict[str, Any]:
        """
        Generate structured JSON response from text prompt.

        Args:
            prompt: User/evaluation prompt containing evidence.
            system_prompt: Instruction rubric for scoring.
            model_role: 'repo' for code/text model or 'doc' for document model.

        Returns:
            Parsed JSON dictionary.
        """
        pass

    @abstractmethod
    async def generate_multimodal_json(
        self,
        prompt: str,
        system_prompt: str = "",
        document_bytes: bytes = b"",
        mime_type: str = "application/pdf",
        model_role: str = "doc",
    ) -> Dict[str, Any]:
        """
        Generate structured JSON response from multimodal document/image.

        Args:
            prompt: Text prompt with evaluation instructions.
            system_prompt: Instruction rubric.
            document_bytes: Raw bytes of PDF or image file.
            mime_type: MIME type (application/pdf, image/png, image/jpeg).
            model_role: 'doc' for document multimodal model.

        Returns:
            Parsed JSON dictionary.
        """
        pass
