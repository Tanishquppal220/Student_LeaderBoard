from datetime import datetime
from typing import Dict, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ScoringWeightsUpdateRequest(BaseModel):
    """Payload to create and activate a new versioned scoring formula."""

    weights: Dict[str, float] = Field(
        ...,
        description="Dictionary mapping category names to percentage weights (must sum to 100)",
    )
    notes: Optional[str] = Field(
        default="Admin scoring formula update",
        max_length=255,
        description="Audit note for formula revision",
    )

    @field_validator("weights")
    @classmethod
    def validate_weights_sum(cls, v: Dict[str, float]) -> Dict[str, float]:
        if not v:
            raise ValueError("Weights dictionary cannot be empty")

        total = sum(float(val) for val in v.values())
        if not (99.9 <= total <= 100.1):
            raise ValueError(
                f"Scoring weights must sum to exactly 100%. Current sum: {round(total, 2)}%"
            )

        for cat, weight in v.items():
            if weight < 0.0:
                raise ValueError(f"Category weight for '{cat}' cannot be negative")

        return {k: round(float(val), 2) for k, val in v.items()}


class ScoringWeightResponse(BaseModel):
    """Representation of an active or historical scoring formula configuration."""

    model_config = ConfigDict(from_attributes=True)

    version: int
    weights: Dict[str, float]
    is_active: bool
    notes: str
    created_at: datetime


class DimensionBreakdown(BaseModel):
    """Detailed score breakdown for an individual evaluation category."""

    name: str
    normalized: float
    weight: float
    points_earned: float


class StudentScoreBreakdownResponse(BaseModel):
    """Complete transparent score breakdown for the authenticated student."""

    composite_score: float
    dimensions: Dict[str, DimensionBreakdown]
