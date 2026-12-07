import logging
from pathlib import Path
from typing import Any, Dict, Optional

from app.core.config import settings
from app.core.llm.factory import get_llm_client
from app.services.evaluators.base import BaseEvaluator, EvaluationResult
from app.services.nlp.name_matching import (
    compute_name_similarity,
    compute_name_similarity_details,
)

logger = logging.getLogger(__name__)

CERTIFICATE_SYSTEM_PROMPT = """You are an expert Credential Verification Officer and Multimodal Document Examiner for a university engineering leaderboard.
Your task is to inspect uploaded certificate documents (PDF or image) or submitted credential metadata, verify authenticity, extract credential details, and assess rigorous technical difficulty.

EVALUATION RUBRIC (5 RIGOR TIERS):
- TIER 1: Proctored Industry Certification (Score: 35.0 - 40.0 pts)
  * High-stakes, independently proctored professional certifications with strict identity verification.
  * Examples: AWS Certified Solutions Architect Professional/Associate, CKA (Certified Kubernetes Administrator), GCP Professional Cloud Architect, Cisco CCNA/CCNP, Red Hat RHCE, Offensive Security OSCP.
- TIER 2: Industry Associate / Specialized Practitioner (Score: 25.0 - 34.0 pts)
  * Recognized technical industry credentials, proctored foundational or developer certifications.
  * Examples: AWS Cloud Practitioner, HashiCorp Terraform Associate, GitHub Actions Certified, Microsoft AZ-900 / AZ-204, Oracle Certified Java Associate.
- TIER 3: Verified Academic / In-Depth Multi-Week Specialization (Score: 15.0 - 24.0 pts)
  * Rigorous multi-module graded specialization with programming assignments and proctored quizzes.
  * Examples: Coursera DeepLearning.ai Specialization, edX MicroMasters, Stanford Online, Udacity Nanodegree.
- TIER 4: Generic Video Completion Certificate (Score: 8.0 - 14.0 pts)
  * Video consumption certificates where completion requires only watching videos with unproctored/optional quizzes.
  * Examples: Udemy 10-hour course, LinkedIn Learning, freeCodeCamp, SoloLearn.
- TIER 5: Attendance / Webinar / Introductory Workshop (Score: 2.0 - 7.0 pts)
  * Participation certificates for single-day seminars, webinars, or non-graded hackathons.

TAMPERING & FORGERY DETECTION:
Inspect fonts, alignment, synthetic text overlays, mismatched dates, or signs of image editing. If tampered, set fraud_flag to true.

OUTPUT FORMAT:
Respond with a single strictly valid JSON object adhering to this schema:
{
  "recipient_name": "<name on certificate or null>",
  "issuing_organization": "<organization or issuer>",
  "credential_title": "<official certificate title>",
  "credential_id": "<serial number, certificate ID, or null>",
  "issue_date": "<YYYY-MM-DD or null>",
  "tier": <int 1-5>,
  "tier_label": "<Tier 1: Proctored Industry | Tier 2: Associate | Tier 3: Graded Specialization | Tier 4: Video Course | Tier 5: Attendance>",
  "score_awarded": <float between 2.0 and 40.0>,
  "confidence_score": <float between 0.0 and 1.0>,
  "fraud_flag": <boolean>,
  "is_tampered_or_edited": <boolean>,
  "justification": "<concise explanation of rigor tier and document verification>",
  "actionable_tips": ["<suggestion 1>", "<suggestion 2>"]
}
"""


def calculate_name_similarity(name1: Optional[str], name2: Optional[str]) -> float:
    """Computes normalized string similarity (0.0 - 1.0) between two names."""
    return compute_name_similarity(name1, name2)


class CertificateEvaluator(BaseEvaluator):
    """
    Evaluator for student certificates using multimodal document inspection (PDF/images)
    and name fuzzy matching to detect forgery and award tiered rigor scores.
    """

    async def evaluate(self, item: Any, student_profile: Any) -> EvaluationResult:
        title = getattr(item, "title", "Certification")
        issuer = getattr(item, "issuer", "")
        document_path = getattr(item, "document_path", None)
        document_mime = getattr(item, "document_mime_type", "application/pdf")
        profile_name = getattr(student_profile, "name", "") if student_profile else ""

        client = get_llm_client()
        raw_result = {}

        # 1. Read document bytes if document_path exists
        doc_bytes = b""
        if document_path:
            full_path = Path(settings.UPLOAD_DIR) / document_path
            if full_path.is_file():
                try:
                    doc_bytes = full_path.read_bytes()
                except Exception as exc:
                    logger.warning(
                        "Could not read certificate file at %s: %s", full_path, exc
                    )

        prompt = f"""INSPECT AND EVALUATE THIS CERTIFICATE:
Submitted Title: {title}
Declared Issuer: {issuer}
Registered Student Name: {profile_name}
Has Uploaded Proof Document: {bool(doc_bytes)}
"""

        # 2. Invoke Multimodal or Text LLM
        if doc_bytes:
            raw_result = await client.generate_multimodal_json(
                prompt=prompt,
                system_prompt=CERTIFICATE_SYSTEM_PROMPT,
                document_bytes=doc_bytes,
                mime_type=document_mime or "application/pdf",
                model_role="doc",
            )
        else:
            raw_result = await client.generate_json(
                prompt=prompt,
                system_prompt=CERTIFICATE_SYSTEM_PROMPT,
                model_role="doc",
            )

        extracted_name = raw_result.get("recipient_name")
        tier = int(raw_result.get("tier", 4))
        tier = max(1, min(5, tier))
        score = float(raw_result.get("score_awarded", 12.0))
        score = max(2.0, min(40.0, score))
        confidence = float(raw_result.get("confidence_score", 0.90))
        confidence = max(0.0, min(1.0, confidence))
        fraud_flag = bool(raw_result.get("fraud_flag", False)) or bool(
            raw_result.get("is_tampered_or_edited", False)
        )
        justification = raw_result.get(
            "justification", f"Evaluated as Tier {tier} certificate."
        )
        clarification_prompt = raw_result.get("clarification_prompt")

        extracted_metadata: Dict[str, Any] = {}

        # 3. Name Match & Fraud Verification
        if profile_name and extracted_name:
            similarity = calculate_name_similarity(profile_name, extracted_name)
            extracted_metadata["name_match"] = compute_name_similarity_details(
                profile_name, extracted_name
            ).to_dict()
            if similarity < 0.60:
                # Name does not match student profile! Blatant identity mismatch
                fraud_flag = True
                confidence = 0.95
                score = 0.0
                justification = (
                    f"Identity Mismatch: Certificate recipient name '{extracted_name}' does not match "
                    f"registered student profile name '{profile_name}' (similarity: {similarity:.2f})."
                )
            elif 0.60 <= similarity < 0.85:
                # Minor name discrepancy (e.g. initial or legal name variation)
                confidence = 0.75
                clarification_prompt = (
                    f"The name on your uploaded certificate appears as '{extracted_name}', while your "
                    f"profile name is '{profile_name}'. Please confirm if this is your legal name or upload "
                    "institutional photo ID verification."
                )
        elif 0.60 <= confidence < 0.85 and not clarification_prompt:
            clarification_prompt = "Please provide a verifiable credential URL or upload your official certificate PDF."

        return EvaluationResult(
            tier=tier,
            tier_label=raw_result.get("tier_label", f"Tier {tier}"),
            score_awarded=score,
            confidence_score=confidence,
            fraud_flag=fraud_flag,
            justification=justification,
            actionable_tips=raw_result.get("actionable_tips", []),
            extracted_metadata=extracted_metadata,
            clarification_prompt=clarification_prompt,
        )
