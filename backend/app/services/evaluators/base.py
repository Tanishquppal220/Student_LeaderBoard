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
