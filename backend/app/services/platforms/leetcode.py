import logging
import math
from typing import Any, Dict, Optional

import httpx

from app.core.redis import get_cached_json, set_cached_json
from app.models.connected_account import PlatformType
from app.services.platforms.base import BasePlatformProvider, PlatformMetrics

logger = logging.getLogger(__name__)

LEETCODE_GRAPHQL_URL = "https://leetcode.com/graphql"

LEETCODE_QUERY = """
query getUserProfile($username: String!) {
  matchedUser(username: $username) {
    username
    profile {
      realName
      userAvatar
      ranking
    }
    submitStatsGlobal {
      acSubmissionNum {
        difficulty
        count
        submissions
      }
    }
  }
  userContestRanking(username: $username) {
    rating
    globalRanking
    totalParticipants
    topPercentage
    badge {
      name
    }
  }
}
"""


class LeetCodeProvider(BasePlatformProvider):
    """Platform provider for LeetCode public GraphQL metrics and scoring."""

    platform_type = PlatformType.LEETCODE

    def calculate_normalized_score(self, stats: Dict[str, Any]) -> float:
        """
        Anti-gaming logarithmic saturation formula for LeetCode:
        RawPoints = (Easy * 1.0) + (Medium * 3.0) + (Hard * 8.0) + max(0, (Rating - 1200) * 0.1)
        Score = 100 * (1 - e^(-RawPoints / 300))
        """
        easy_solved = float(stats.get("easy_solved", 0))
        medium_solved = float(stats.get("medium_solved", 0))
        hard_solved = float(stats.get("hard_solved", 0))
        contest_rating = float(stats.get("contest_rating") or 0.0)

        rating_bonus = (
            max(0.0, (contest_rating - 1200.0) * 0.1)
            if contest_rating > 1200.0
            else 0.0
        )

        raw_points = (
            (easy_solved * 1.0)
            + (medium_solved * 3.0)
            + (hard_solved * 8.0)
            + rating_bonus
        )

        if raw_points <= 0.0:
            return 0.0

        # Saturation constant K = 300.0
        score = 100.0 * (1.0 - math.exp(-raw_points / 300.0))
        return round(min(100.0, max(0.0, score)), 2)

    async def fetch_metrics(
        self, username: str, access_token: Optional[str] = None
    ) -> PlatformMetrics:
        """Fetch LeetCode stats via public GraphQL API with Redis caching."""
        clean_username = username.strip()
        cache_key = f"platform:leetcode:{clean_username.lower()}"

        cached = await get_cached_json(cache_key)
        if cached:
            return PlatformMetrics(**cached)

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) StudentLeaderboard/1.0",
            "Referer": f"https://leetcode.com/{clean_username}/",
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                LEETCODE_GRAPHQL_URL,
                json={
                    "query": LEETCODE_QUERY,
                    "variables": {"username": clean_username},
                },
                headers=headers,
            )

            if resp.status_code != 200:
                raise ValueError(
                    f"LeetCode API query failed with status {resp.status_code}"
                )

            data = resp.json()
            matched_user = data.get("data", {}).get("matchedUser")
            if not matched_user:
                raise ValueError(f"LeetCode user '{clean_username}' was not found.")

            profile = matched_user.get("profile") or {}
            display_name = profile.get("realName") or clean_username
            avatar_url = profile.get("userAvatar")
            ranking = profile.get("ranking")

            # Extract Solved Counts
            submit_stats = (
                matched_user.get("submitStatsGlobal", {}).get("acSubmissionNum") or []
            )
            easy_solved = 0
            medium_solved = 0
            hard_solved = 0
            total_solved = 0

            for entry in submit_stats:
                diff = entry.get("difficulty", "").lower()
                count = entry.get("count", 0)
                if diff == "all":
                    total_solved = count
                elif diff == "easy":
                    easy_solved = count
                elif diff == "medium":
                    medium_solved = count
                elif diff == "hard":
                    hard_solved = count

            if total_solved == 0:
                total_solved = easy_solved + medium_solved + hard_solved

            # Extract Contest Ranking
            contest = data.get("data", {}).get("userContestRanking") or {}
            contest_rating = (
                round(contest.get("rating"), 1) if contest.get("rating") else None
            )
            global_ranking = contest.get("globalRanking")
            top_percentage = contest.get("topPercentage")

            stats = {
                "total_solved": total_solved,
                "easy_solved": easy_solved,
                "medium_solved": medium_solved,
                "hard_solved": hard_solved,
                "ranking": ranking,
                "contest_rating": contest_rating,
                "contest_global_ranking": global_ranking,
                "top_percentage": top_percentage,
            }

            normalized_score = self.calculate_normalized_score(stats)

            result = PlatformMetrics(
                platform=PlatformType.LEETCODE,
                username=clean_username,
                display_name=display_name,
                avatar_url=avatar_url,
                profile_url=f"https://leetcode.com/{clean_username}/",
                stats=stats,
                normalized_score=normalized_score,
            )

            # Cache in Redis (12-hour TTL)
            await set_cached_json(cache_key, result.model_dump(), ttl_seconds=43200)
            return result
