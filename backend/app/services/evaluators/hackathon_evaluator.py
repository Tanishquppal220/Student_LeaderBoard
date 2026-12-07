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

HACKATHON_SYSTEM_PROMPT = """You are an expert Hackathon Judge and Collegiate Competitive Tech Arbitrator.
Your task is to evaluate hackathon participation or award credentials based on event stature, scale, organizer prestige, competitive placement, and prize amount.

EVALUATION RUBRIC (4 COMPETITIVE TIERS):
- TIER 1: National / Global Premier Hackathons (Score: 40.0 - 50.0 pts)
  * Massive scale hackathons with strict national screening, tens of thousands of applicants.
  * Examples: Smart India Hackathon (SIH), ETHIndia, HackMIT, CalHacks, MLH Global Winner, NASA Space Apps Global Winner.
  * Winner / 1st Place: 46.0 - 50.0 pts.
  * 2nd / 3rd Place / Top Finalist: 38.0 - 45.0 pts.
- TIER 2: Major Regional / Inter-Collegiate / Corporate Hackathons (Score: 28.0 - 39.0 pts)
  * Organized by premier universities (IIT, NIT, BITS, MIT) or major tech companies (Google, Microsoft Imagine Cup, Amazon HackOn).
  * Winner / 1st Place: 33.0 - 39.0 pts.
  * 2nd / 3rd / Runner-up: 28.0 - 32.0 pts.
- TIER 3: Category / Track Winner / Finalist / Local Collegiate Hackathons (Score: 18.0 - 27.0 pts)
  * Finalists, Best UI/UX, Best Domain Track award, or top-10 finishes in university hackathons.
- TIER 4: General Participant (Score: 8.0 - 17.0 pts)
  * Participation and submission without podium placement.

OUTPUT FORMAT:
Respond with a single strictly valid JSON object adhering to this schema:
{
  "student_name": "<name on certificate or null>",
  "event_name": "<event name>",
  "organizer": "<organizing entity>",
  "position": "<normalized placement: 1st, 2nd, 3rd, finalist, participant>",
  "tier": <int 1-4>,
  "tier_label": "<Tier 1: National Premier | Tier 2: Regional Winner | Tier 3: Finalist | Tier 4: Participant>",
  "score_awarded": <float between 8.0 and 50.0>,
  "confidence_score": <float between 0.0 and 1.0>,
  "fraud_flag": <boolean>,
  "justification": "<concise explanation of event tier and placement>",
  "actionable_tips": ["<suggestion 1>", "<suggestion 2>"]
}
"""


class HackathonEvaluator(BaseEvaluator):
    """
    Evaluator for hackathon achievements inspecting event prestige,
    competitive placement, prize amounts, and certificate proof.
    """

    async def evaluate(self, item: Any, student_profile: Any) -> EvaluationResult:
        name = getattr(item, "name", "Hackathon")
        organizer = getattr(item, "organizer", "")
        year = getattr(item, "year", 2026)
        position = (
            str(getattr(item, "position", "participant") or "participant")
            .lower()
            .strip()
        )
        prize = getattr(item, "prize_amount", None)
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
                        "Could not read hackathon proof file at %s: %s", full_path, exc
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

        prompt = f"""EVALUATE THIS HACKATHON PARTICIPATION / AWARD:
Event Name: {name}
Organizer: {organizer}
Year: {year}
Claimed Position: {position}
Prize Awarded: {prize if prize else "None / Unspecified"}
Registered Student Name: {profile_name}
Has Uploaded Proof Document: {bool(doc_bytes)}
{ocr_section}"""

        # 2. Invoke LLM Gateway
        if doc_bytes:
            raw_result = await client.generate_multimodal_json(
                prompt=prompt,
                system_prompt=HACKATHON_SYSTEM_PROMPT,
                document_bytes=doc_bytes,
                mime_type=document_mime or "application/pdf",
                model_role="doc",
            )
        else:
            raw_result = await client.generate_json(
                prompt=prompt,
                system_prompt=HACKATHON_SYSTEM_PROMPT,
                model_role="doc",
            )

        extracted_name = raw_result.get("student_name")
        tier = int(raw_result.get("tier", 4))
        tier = max(1, min(4, tier))
        score = float(raw_result.get("score_awarded", 12.0))
        score = max(8.0, min(50.0, score))
        confidence = float(raw_result.get("confidence_score", 0.90))
        confidence = max(0.0, min(1.0, confidence))
        fraud_flag = bool(raw_result.get("fraud_flag", False))
        justification = raw_result.get(
            "justification", f"Evaluated as Tier {tier} hackathon."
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
                    f"Identity Mismatch: Hackathon certificate recipient '{extracted_name}' does not match "
                    f"student profile name '{profile_name}' (similarity: {similarity:.2f})."
                )
            elif 0.60 <= similarity < 0.85:
                confidence = 0.75
                clarification_prompt = (
                    f"The name on your hackathon certificate appears as '{extracted_name}', while your "
                    f"profile name is '{profile_name}'. Please verify your team roster or upload student ID."
                )
        elif 0.60 <= confidence < 0.85 and not clarification_prompt:
            clarification_prompt = "Please provide a link to the official hackathon project gallery or upload certificate proof."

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
