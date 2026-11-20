import logging
from typing import Any, Dict, Optional

from app.core.llm.base import BaseLLMClient

logger = logging.getLogger(__name__)


class MockLLMProvider(BaseLLMClient):
    """
    Hermetic mock LLM provider for unit tests, offline local development,
    and CI pipelines without consuming external LLM quota.
    """

    def __init__(self, custom_mock_response: Optional[Dict[str, Any]] = None):
        self.custom_mock_response = custom_mock_response

    async def generate_json(
        self,
        prompt: str,
        system_prompt: str = "",
        model_role: str = "repo",
    ) -> Dict[str, Any]:
        if self.custom_mock_response:
            return self.custom_mock_response

        if model_role == "doc":
            return {
                "recipient_name": "Mock Student",
                "issuing_organization": "Amazon Web Services",
                "credential_title": "AWS Certified Solutions Architect - Associate",
                "credential_id": "AWS-PSA-982172",
                "issue_date": "2026-05-15",
                "tier": 1,
                "tier_label": "Tier 1: Proctored Industry Certification",
                "score_awarded": 38.0,
                "confidence_score": 0.95,
                "fraud_flag": False,
                "is_tampered_or_edited": False,
                "stipend_monthly": 45000.0,
                "company_name": "Google",
                "role_title": "Software Engineering Intern",
                "duration_months": 3,
                "justification": "Mock evaluation: official verified credential.",
                "actionable_tips": ["Keep credentials updated."],
            }

        # Default deterministic mock response for code/project evaluation
        return {
            "tier": 3,
            "tier_label": "Fullstack MVP",
            "score_awarded": 25.0,
            "confidence_score": 0.92,
            "fraud_flag": False,
            "justification": "Mock evaluation: repository contains frontend, backend, and database schema.",
            "actionable_tips": [
                "Add automated unit tests in a tests/ directory",
                "Include CI/CD configuration via GitHub Actions",
            ],
            "dimensions": {
                "architectural_depth": 7.5,
                "code_quality": 8.0,
                "engineering_rigor": 7.0,
                "originality": 8.5,
            },
        }

    async def generate_multimodal_json(
        self,
        prompt: str,
        system_prompt: str = "",
        document_bytes: bytes = b"",
        mime_type: str = "application/pdf",
        model_role: str = "doc",
    ) -> Dict[str, Any]:
        if self.custom_mock_response:
            return self.custom_mock_response

        # Default deterministic mock response for certificate / internship OCR
        return {
            "recipient_name": "Mock Student",
            "issuing_organization": "Amazon Web Services",
            "credential_title": "AWS Certified Solutions Architect - Associate",
            "credential_id": "AWS-PSA-982172",
            "issue_date": "2026-05-15",
            "tier": 1,
            "tier_label": "Tier 1: Proctored Industry Certification",
            "score_awarded": 38.0,
            "confidence_score": 0.95,
            "fraud_flag": False,
            "is_tampered_or_edited": False,
            "stipend_monthly": 45000.0,
            "justification": "Mock evaluation: official verified credential with valid organization logo and signature.",
            "actionable_tips": [
                "Keep credentials updated on professional profiles like LinkedIn.",
            ],
        }
