import logging
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from app.core.config import settings
from app.services.nlp.skill_extractor import normalize_skill_list

logger = logging.getLogger(__name__)


def read_document_bytes(
    document_path: Optional[str],
    raw_bytes: Any,
    label: str = "document",
    student_id: Any = None,
) -> bytes:
    """Safely load uploaded document bytes within UPLOAD_DIR (and student folder when known)."""
    if document_path:
        upload_root = Path(settings.UPLOAD_DIR).resolve()
        allowed_root = (
            (upload_root / str(student_id)).resolve()
            if student_id is not None
            else upload_root
        )
        raw_path = Path(document_path)
        if not raw_path.is_absolute():
            candidate = (upload_root / raw_path).resolve()
            if candidate.is_relative_to(allowed_root) and candidate.is_file():
                try:
                    return candidate.read_bytes()
                except Exception as exc:
                    logger.warning(
                        "Could not read %s file at %s: %s", label, candidate, exc
                    )
            else:
                logger.warning(
                    "Blocked invalid or cross-tenant %s path '%s' for student_id=%s",
                    label,
                    document_path,
                    student_id,
                )
        else:
            logger.warning(
                "Blocked absolute %s path '%s' for student_id=%s",
                label,
                document_path,
                student_id,
            )
    if isinstance(raw_bytes, (bytes, bytearray)) and raw_bytes:
        return bytes(raw_bytes)
    return b""


def coerce_llm_text(value: Any, fallback: str = "") -> str:
    """Coerce structured LLM text fields (str/dict/list) into plain prose."""
    if value is None:
        return fallback
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or fallback
    if isinstance(value, dict):
        parts: List[str] = []
        for k, v in value.items():
            formatted_v = coerce_llm_text(v, "")
            if formatted_v:
                label = str(k).replace("_", " ").strip().capitalize()
                parts.append(f"{label}: {formatted_v}")
        return "\n".join(parts) if parts else fallback
    if isinstance(value, (list, tuple)):
        parts = [coerce_llm_text(item, "") for item in value]
        joined = " ".join(p for p in parts if p)
        return joined or fallback
    return str(value).strip() or fallback


def coerce_string_list(value: Any, limit: Optional[int] = None) -> List[str]:
    """Normalize LLM list fields (handling strings or nested dicts) into List[str]."""
    if not value:
        return []
    if isinstance(value, str):
        items = [
            line.lstrip("-*• \t").strip()
            for line in value.splitlines()
            if line.lstrip("-*• \t").strip()
        ]
    elif isinstance(value, (list, tuple)):
        items = [coerce_llm_text(item, "") for item in value]
        items = [item for item in items if item]
    else:
        text = coerce_llm_text(value, "")
        items = [text] if text else []
    return items[:limit] if limit is not None else items


def canonical_skills(value: Any, limit: Optional[int] = None) -> List[str]:
    """Coerce skill inputs and normalize aliases (e.g. nextjs -> Next.js) cleanly."""
    if not value:
        return []
    if isinstance(value, str):
        raw_items: List[str] = []
        for line in value.splitlines():
            for part in line.split(","):
                cleaned = part.lstrip("-*• \t").strip()
                if cleaned:
                    raw_items.append(cleaned)
    else:
        raw_items = coerce_string_list(value)
    return normalize_skill_list(raw_items, limit=limit)


def coerce_numeric(value: Any, default: float) -> float:
    """Parse int/float or leading numeric token from LLM fields safely."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        match = re.search(r"-?\d+(?:\.\d+)?", value)
        if match:
            try:
                return float(match.group(0))
            except ValueError:
                pass
    return default


class EvaluationResult(BaseModel):
    """Normalized structured evaluation output for any achievement category."""

    tier: int = Field(ge=1, le=5, description="Complexity or rigor tier (1 to 5)")
    tier_label: str = Field(description="Human readable tier descriptor")
    score_awarded: float = Field(
        ge=0.0, le=50.0, description="Normalized score points (0.0 to 50.0)"
    )
    confidence_score: float = Field(
        ge=0.0, le=1.0, description="AI confidence score (0.0 to 1.0)"
    )
    fraud_flag: bool = Field(
        default=False, description="Flagged for suspicion or forgery"
    )
    justification: str = Field(
        description="Detailed rationale explaining the score and tier"
    )
    actionable_tips: List[str] = Field(
        default_factory=list,
        description="Suggestions for the student to improve their achievement",
    )
    dimensions: Dict[str, float] = Field(
        default_factory=dict, description="Category-specific dimensional sub-scores"
    )
    dimension_reasons: Dict[str, str] = Field(
        default_factory=dict,
        description="Per-dimension technical explanations grounded in evidence",
    )
    inspected_files: List[str] = Field(
        default_factory=list,
        description="Repository files or artifacts sampled during evaluation",
    )
    crawl_signals: Dict[str, bool] = Field(
        default_factory=dict,
        description="Automated architectural signals detected from repository tree",
    )
    authorship_signals: Dict[str, Any] = Field(
        default_factory=dict,
        description="Verified git authorship, commit span, and anti-backdating telemetry",
    )
    crawl_error: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Structured upstream crawl/API error details when inspection failed",
    )
    suggested_title: Optional[str] = Field(
        default=None,
        description="Clean project title extracted by AI from README and repository",
    )
    extracted_description: Optional[str] = Field(
        default=None,
        description="Concise project summary extracted by AI from README and code",
    )
    detected_tech_stack: List[str] = Field(
        default_factory=list,
        description="Technologies detected by AI from repository manifests and code",
    )
    extracted_metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Structured NLP, OCR, and AST metadata extracted during evaluation",
    )
    clarification_prompt: Optional[str] = Field(
        default=None,
        description="Prompt generated when confidence is ambiguous (60-84%) requesting proof",
    )

    @field_validator("detected_tech_stack", mode="before")
    @classmethod
    def _normalize_detected_tech_stack(cls, value: Any) -> List[str]:
        return canonical_skills(value)


class BaseEvaluator(ABC):
    """Abstract base class for domain achievement evaluators."""

    @abstractmethod
    async def evaluate(self, item: Any, student_profile: Any) -> EvaluationResult:
        """
        Evaluate an achievement item for a given student profile.

        Args:
            item: Achievement database model instance (Project, Certification, etc.).
            student_profile: StudentProfile database model instance.

        Returns:
            EvaluationResult dataclass.
        """
        pass
