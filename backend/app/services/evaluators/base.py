from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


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
    clarification_prompt: Optional[str] = Field(
        default=None,
        description="Prompt generated when confidence is ambiguous (60-84%) requesting proof",
    )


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
