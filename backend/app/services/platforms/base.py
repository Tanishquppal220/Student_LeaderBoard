from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.connected_account import PlatformType


class PlatformMetrics(BaseModel):
    """Normalized metrics returned by a platform provider."""

    model_config = ConfigDict(from_attributes=True)

    platform: PlatformType
    username: str
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    profile_url: str
    stats: Dict[str, Any] = Field(default_factory=dict)
    normalized_score: float = Field(default=0.0, ge=0.0, le=100.0)


class BasePlatformProvider(ABC):
    """Abstract Strategy Provider for third-party developer & coding platforms."""

    platform_type: PlatformType

    @abstractmethod
    async def fetch_metrics(
        self, username: str, access_token: Optional[str] = None
    ) -> PlatformMetrics:
        """Fetch real-time metrics for a given username or authenticated token."""
        pass

    @abstractmethod
    def calculate_normalized_score(self, stats: Dict[str, Any]) -> float:
        """Calculate a 0.0 to 100.0 score based on platform stats with saturation curves."""
        pass
