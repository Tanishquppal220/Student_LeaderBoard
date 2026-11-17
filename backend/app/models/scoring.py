from typing import Any, Dict

from sqlalchemy import JSON, Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import TimeStampedModel


class ScoringWeight(TimeStampedModel):
    """Dynamic scoring formula configuration versioned and managed by admins."""

    __tablename__ = "scoring_weights"

    version: Mapped[int] = mapped_column(
        Integer,
        unique=True,
        index=True,
        nullable=False,
    )
    weights: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        index=True,
        nullable=False,
    )
    notes: Mapped[str] = mapped_column(
        String(255),
        default="Default scoring formula",
        nullable=False,
    )
