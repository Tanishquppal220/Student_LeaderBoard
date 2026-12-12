import logging
import re
from typing import Any, Dict, List, Optional

import httpx

from app.core.llm.factory import get_llm_client
from app.services.evaluators.base import (
    BaseEvaluator,
    EvaluationResult,
    coerce_llm_text,
    coerce_numeric,
    coerce_string_list,
)
from app.services.evaluators.certificate_evaluator import calculate_name_similarity

logger = logging.getLogger(__name__)

PUBLICATION_SYSTEM_PROMPT = """You are an expert Academic Research Dean and Publication Auditor.
Your task is to evaluate research publications submitted by engineering students based on venue prestige, indexing, peer review rigor, and impact factor.

EVALUATION RUBRIC (3 ACADEMIC TIERS):
- TIER 1: Premier International Journal / A* Conference (Score: 35.0 - 40.0 pts)
  * IEEE Transactions, ACM Transactions, Springer, Elsevier, Nature, Science, NeurIPS, ICML, CVPR, ACL, KDD.
  * Rigorously peer-reviewed, high citation index, verified CrossRef indexing.
- TIER 2: Peer-Reviewed Scopus / Web of Science Conference / Top Preprints (Score: 20.0 - 34.0 pts)
  * Recognized international IEEE/Springer conference proceedings or arXiv preprints with verified methodology.
- TIER 3: National / Regional Conference / Departmental Symposium (Score: 10.0 - 19.0 pts)
  * Local university proceedings, student research symposiums, workshop papers.

OUTPUT FORMAT:
Respond with a single strictly valid JSON object adhering to this schema:
{
  "tier": <int 1-3>,
  "tier_label": "<Tier 1: Premier Journal/A* | Tier 2: Peer-Reviewed Scopus | Tier 3: Regional/Symposium>",
  "score_awarded": <float between 10.0 and 40.0>,
  "confidence_score": <float between 0.0 and 1.0>,
  "fraud_flag": <boolean>,
  "justification": "<concise explanation of venue prestige and impact>",
  "actionable_tips": ["<research advice 1>", "<advice 2>"]
}
"""


def extract_doi_string(raw_url_or_doi: Optional[str]) -> Optional[str]:
    """Extracts standardized clean DOI (e.g. '10.1109/CVPR.2024.123') from URL or string."""
    if not raw_url_or_doi:
        return None
    match = re.search(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", raw_url_or_doi.strip())
    if match:
        return match.group(0).rstrip(".,;")
    return None


class PublicationEvaluator(BaseEvaluator):
    """
    Evaluator for student research publications using CrossRef REST API
    for deterministic DOI verification, venue indexing, and co-authorship matching.
    """

    async def evaluate(self, item: Any, student_profile: Any) -> EvaluationResult:
        title = getattr(item, "title", "Research Publication")
        venue = getattr(item, "journal_or_conference", "")
        year = getattr(item, "year", 2026)
        raw_doi = getattr(item, "doi_url", None)
        impact_factor = getattr(item, "impact_factor", None)
        profile_name = getattr(student_profile, "name", "") if student_profile else ""

        doi = extract_doi_string(raw_doi)
        crossref_data: Dict[str, Any] = {}
        crossref_error: Optional[str] = None
        author_matched = False
        authors_found: List[str] = []

        # 1. Deterministic CrossRef API Check
        if doi:
            try:
                headers = {
                    "User-Agent": "StudentLeaderboardVerifier/1.0 (mailto:admin@leaderboard.internal)"
                }
                async with httpx.AsyncClient(timeout=8.0) as http_client:
                    res = await http_client.get(
                        f"https://api.crossref.org/works/{doi}", headers=headers
                    )
                    if res.status_code == 200:
                        msg = res.json().get("message", {})
                        crossref_data = {
                            "title": msg.get("title", [title])[0]
                            if msg.get("title")
                            else title,
                            "container_title": msg.get("container-title", [venue])[0]
                            if msg.get("container-title")
                            else venue,
                            "publisher": msg.get("publisher", ""),
                            "type": msg.get("type", "journal-article"),
                        }
                        raw_authors = msg.get("author", [])
                        for a in raw_authors:
                            family = a.get("family", "")
                            given = a.get("given", "")
                            full_a = f"{given} {family}".strip()
                            if full_a:
                                authors_found.append(full_a)

                        if profile_name and authors_found:
                            for author_name in authors_found:
                                if (
                                    calculate_name_similarity(profile_name, author_name)
                                    >= 0.75
                                ):
                                    author_matched = True
                                    break
                    elif res.status_code == 404:
                        crossref_error = f"DOI '{doi}' was not found in CrossRef registry (HTTP 404)."
                    else:
                        crossref_error = f"CrossRef registry returned HTTP {res.status_code}."
            except Exception as exc:
                logger.warning("CrossRef API error for DOI %s: %s", doi, exc)
                crossref_error = f"CrossRef lookup failed: {exc}"

        # 2. Build Evidence Prompt for LLM Gateway
        prompt = f"""EVALUATE THIS RESEARCH PUBLICATION:
Declared Title: {title}
Declared Venue: {venue}
Publication Year: {year}
Declared Impact Factor: {impact_factor if impact_factor else "Unspecified"}
DOI String: {doi or "None"}
Registered Student Name: {profile_name}

CROSSREF REGISTRY EVIDENCE:
Verified by CrossRef: {bool(crossref_data)}
CrossRef Lookup Error: {crossref_error or "None"}
Official Venue: {crossref_data.get("container_title", venue)}
Publisher: {crossref_data.get("publisher", "Unverified")}
Authors Registered in CrossRef: {", ".join(authors_found) if authors_found else "None found"}
Student Co-Authorship Verified: {author_matched}
"""

        client = get_llm_client()
        raw_result = await client.generate_json(
            prompt=prompt,
            system_prompt=PUBLICATION_SYSTEM_PROMPT,
            model_role="repo",
        )

        tier = max(1, min(3, int(round(coerce_numeric(raw_result.get("tier"), 2.0)))))
        score = max(10.0, min(40.0, coerce_numeric(raw_result.get("score_awarded"), 25.0)))
        confidence = max(
            0.0, min(1.0, coerce_numeric(raw_result.get("confidence_score"), 0.90))
        )
        fraud_flag = bool(raw_result.get("fraud_flag", False))
        justification = coerce_llm_text(
            raw_result.get("justification"), f"Evaluated as Tier {tier} publication."
        )
        clarification_prompt = (
            coerce_llm_text(raw_result.get("clarification_prompt")) or None
        )

        extracted_metadata: Dict[str, Any] = {}
        if doi:
            extracted_metadata["doi"] = doi
            extracted_metadata["crossref_verified"] = bool(crossref_data)
        if crossref_error:
            extracted_metadata["crossref_error"] = crossref_error

        # Authorship enforcement if CrossRef returned authors but student wasn't among them
        if crossref_data and authors_found and not author_matched and profile_name:
            fraud_flag = True
            confidence = 0.98
            score = 0.0
            clarification_prompt = None
            justification = (
                f"Authorship Mismatch: Student '{profile_name}' is not listed among verified co-authors "
                f"({', '.join(authors_found[:3])}...) in CrossRef DOI registry for this paper."
            )
        elif fraud_flag:
            score = 0.0
            clarification_prompt = None
        elif crossref_error:
            confidence = min(confidence, 0.75)
            if not clarification_prompt:
                clarification_prompt = (
                    f"{crossref_error} Please verify the DOI URL or provide indexed proceedings link."
                )
        elif 0.60 <= confidence < 0.85 and not clarification_prompt:
            clarification_prompt = (
                "Please provide a valid CrossRef DOI or direct link to the indexed proceedings."
            )

        return EvaluationResult(
            tier=tier,
            tier_label=coerce_llm_text(raw_result.get("tier_label"), f"Tier {tier}"),
            score_awarded=score,
            confidence_score=confidence,
            fraud_flag=fraud_flag,
            justification=justification,
            actionable_tips=coerce_string_list(raw_result.get("actionable_tips")),
            clarification_prompt=clarification_prompt,
            extracted_metadata=extracted_metadata,
        )
