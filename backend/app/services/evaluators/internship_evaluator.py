import logging
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.core.llm.factory import get_llm_client
from app.services.evaluators.base import BaseEvaluator, EvaluationResult
from app.services.evaluators.certificate_evaluator import calculate_name_similarity
from app.services.nlp.document_extractor import (
    build_ocr_prompt_and_metadata,
    extract_document_content_async,
)

logger = logging.getLogger(__name__)

INTERNSHIP_SYSTEM_PROMPT = """You are an expert Corporate Placement Officer and Technical Internship Auditor for an engineering university.
Your task is to inspect internship offer letters or experience certificates (PDF/image) or submitted role metadata, verify authenticity, and evaluate enterprise prestige and technical rigor.

EVALUATION RUBRIC (4 PRESTIGE TIERS):
- TIER 1: Global Tech / FAANG / Fortune 100 / Tier-1 Research Labs (Score: 40.0 - 50.0 pts)
  * Industry leaders with notoriously rigorous technical hiring bars.
  * Examples: Google, Microsoft, Amazon, Meta, Apple, NVIDIA, Intel, Cisco, Goldman Sachs, ISRO, DRDO, CERN.
- TIER 2: High-Growth Funded Tech Startup / Unicorn / Established Product Company (Score: 28.0 - 39.0 pts)
  * Venture-backed technology companies, unicorns, or recognized product engineering firms.
  * Examples: Postman, Razorpay, Zepto, Swiggy, Zomato, Stripe, Databricks, Atlassian, Adobe.
- TIER 3: Early-Stage Tech Startup / IT Solutions / Regional Agency (Score: 16.0 - 27.0 pts)
  * Seed/Pre-Series A startups, software consulting agencies, local dev shops, or university research assistantships.
- TIER 4: Campus Ambassador / Non-Technical Role / Unverified Listing (Score: 5.0 - 15.0 pts)
  * Social media marketing, campus ambassador programs, data entry, non-engineering operations, or unverified certificates.

STIPEND BONUS:
A paid stipend reflects rigorous meritocratic selection. If a positive monthly stipend is identified, factor a +5 point validation bonus into the score (not exceeding 50.0 total points).

OUTPUT FORMAT:
Respond with a single strictly valid JSON object adhering to this schema:
{
  "student_name": "<name on letter or null>",
  "company_name": "<verified corporate name>",
  "role_title": "<internship job title>",
  "duration_months": <int>,
  "stipend_monthly": <float or 0.0>,
  "tier": <int 1-4>,
  "tier_label": "<Tier 1: Global Tech | Tier 2: Funded Startup | Tier 3: Early Startup | Tier 4: Campus Ambassador>",
  "score_awarded": <float between 5.0 and 50.0>,
  "confidence_score": <float between 0.0 and 1.0>,
  "fraud_flag": <boolean>,
  "is_official_letterhead": <boolean>,
  "justification": "<concise explanation of company tier, role depth, and stipend verification>",
  "actionable_tips": ["<career tip 1>", "<tip 2>"]
}
"""


class InternshipEvaluator(BaseEvaluator):
    """
    Evaluator for student internships using multimodal offer letter inspection,
    company prestige tiering, and stipend validation bonuses.
    """

    async def evaluate(self, item: Any, student_profile: Any) -> EvaluationResult:
        company = getattr(item, "company", "Company")
        role = getattr(item, "role", "Intern")
        duration = getattr(item, "duration_months", 1) or 1
        stipend_declared = getattr(item, "stipend_monthly", None)
        document_path = getattr(item, "document_path", None)
        document_mime = getattr(item, "document_mime_type", "application/pdf")
        profile_name = getattr(student_profile, "name", "") if student_profile else ""

        client = get_llm_client()

        # 1. Read document bytes if available
        doc_bytes = b""
        if document_path:
            full_path = Path(settings.UPLOAD_DIR) / document_path
            if full_path.is_file():
                try:
                    doc_bytes = full_path.read_bytes()
                except Exception as exc:
                    logger.warning(
                        "Could not read offer letter file at %s: %s", full_path, exc
                    )
        if not doc_bytes:
            raw_bytes = getattr(item, "document_bytes", b"")
            if isinstance(raw_bytes, (bytes, bytearray)) and raw_bytes:
                doc_bytes = bytes(raw_bytes)

        ocr_section = ""
        extracted_metadata: dict[str, Any] = {}
        if doc_bytes:
            extracted_doc = await extract_document_content_async(
                doc_bytes,
                document_mime or "application/pdf",
                settings,
            )
            ocr_section, extracted_metadata = build_ocr_prompt_and_metadata(
                extracted_doc
            )

        prompt = f"""INSPECT AND EVALUATE THIS INTERNSHIP EXPERIENCE:
Submitted Company: {company}
Submitted Role: {role}
Declared Duration: {duration} months
Declared Monthly Stipend: {stipend_declared or "Unspecified"}
Registered Student Name: {profile_name}
Has Uploaded Proof Document: {bool(doc_bytes)}
{ocr_section}"""

        # 2. Invoke LLM Gateway
        if doc_bytes:
            raw_result = await client.generate_multimodal_json(
                prompt=prompt,
                system_prompt=INTERNSHIP_SYSTEM_PROMPT,
                document_bytes=doc_bytes,
                mime_type=document_mime or "application/pdf",
                model_role="doc",
            )
        else:
            raw_result = await client.generate_json(
                prompt=prompt,
                system_prompt=INTERNSHIP_SYSTEM_PROMPT,
                model_role="doc",
            )

        extracted_name = raw_result.get("student_name")
        tier = int(raw_result.get("tier", 3))
        tier = max(1, min(4, tier))
        score = float(raw_result.get("score_awarded", 20.0))
        stipend_verified = float(raw_result.get("stipend_monthly", 0.0) or 0.0)

        # Apply +5.0 bonus if stipend verified > 0 and not already at max
        if (
            stipend_verified > 0 or (stipend_declared and stipend_declared > 0)
        ) and score < 45.0:
            score = min(50.0, score + 5.0)

        confidence = float(raw_result.get("confidence_score", 0.90))
        confidence = max(0.0, min(1.0, confidence))
        fraud_flag = bool(raw_result.get("fraud_flag", False))
        justification = raw_result.get(
            "justification", f"Evaluated as Tier {tier} internship."
        )
        clarification_prompt = raw_result.get("clarification_prompt")

        # 3. Name & Identity Verification
        if profile_name and extracted_name:
            similarity = calculate_name_similarity(profile_name, extracted_name)
            if similarity < 0.60:
                fraud_flag = True
                confidence = 0.95
                score = 0.0
                justification = (
                    f"Identity Mismatch: Offer letter recipient name '{extracted_name}' does not match "
                    f"student profile name '{profile_name}' (similarity: {similarity:.2f})."
                )
            elif 0.60 <= similarity < 0.85:
                confidence = 0.75
                clarification_prompt = (
                    f"The name on your internship offer letter appears as '{extracted_name}', while your "
                    f"profile name is '{profile_name}'. Please upload proof of your institutional student ID."
                )
        elif 0.60 <= confidence < 0.85 and not clarification_prompt:
            clarification_prompt = "Please provide an official corporate email verification or offer letter document."

        return EvaluationResult(
            tier=tier,
            tier_label=raw_result.get("tier_label", f"Tier {tier}"),
            score_awarded=score,
            confidence_score=confidence,
            fraud_flag=fraud_flag,
            justification=justification,
            actionable_tips=raw_result.get("actionable_tips", []),
            clarification_prompt=clarification_prompt,
            extracted_metadata=extracted_metadata,
        )
