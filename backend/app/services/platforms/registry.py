import logging
from typing import Any, Dict, Optional

from app.models.connected_account import PlatformType
from app.services.platforms.base import BasePlatformProvider, PlatformMetrics
from app.services.platforms.github import GitHubProvider
from app.services.platforms.leetcode import LeetCodeProvider

logger = logging.getLogger(__name__)


class CodeforcesProvider(BasePlatformProvider):
    """Placeholder stub for future Codeforces integration."""

    platform_type = PlatformType.CODEFORCES

    def calculate_normalized_score(self, stats: Dict[str, Any]) -> float:
        rating = float(stats.get("rating", 0))
        # Diminishing returns curve for rating
        return round(min(100.0, max(0.0, rating / 25.0)), 2)

    async def fetch_metrics(
        self, username: str, access_token: Optional[str] = None
    ) -> PlatformMetrics:
        raise NotImplementedError(
            "Codeforces integration will be activated in an upcoming update."
        )


class CodeChefProvider(BasePlatformProvider):
    """Placeholder stub for future CodeChef integration."""

    platform_type = PlatformType.CODECHEF

    def calculate_normalized_score(self, stats: Dict[str, Any]) -> float:
        rating = float(stats.get("rating", 0))
        return round(min(100.0, max(0.0, rating / 25.0)), 2)

    async def fetch_metrics(
        self, username: str, access_token: Optional[str] = None
    ) -> PlatformMetrics:
        raise NotImplementedError(
            "CodeChef integration will be activated in an upcoming update."
        )


# Global Registry mapping platform types to provider instances
_PLATFORM_PROVIDERS: Dict[PlatformType, BasePlatformProvider] = {
    PlatformType.GITHUB: GitHubProvider(),
    PlatformType.LEETCODE: LeetCodeProvider(),
    PlatformType.CODEFORCES: CodeforcesProvider(),
    PlatformType.CODECHEF: CodeChefProvider(),
}


def get_platform_provider(platform: PlatformType) -> BasePlatformProvider:
    """Retrieve the provider instance for a supported developer platform."""
    provider = _PLATFORM_PROVIDERS.get(platform)
    if not provider:
        raise ValueError(f"Platform '{platform}' is not supported.")
    return provider
