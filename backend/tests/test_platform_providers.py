from unittest.mock import AsyncMock, patch

import pytest

from app.models.connected_account import PlatformType
from app.services.platforms import (
    GitHubOAuthHelper,
    GitHubProvider,
    LeetCodeProvider,
    OAuthNotConfiguredError,
    get_platform_provider,
)


def test_github_scoring_curve():
    provider = GitHubProvider()

    # 1. Zero stats
    assert provider.calculate_normalized_score({}) == 0.0

    # 2. Typical student profile
    stats = {
        "public_repos": 8,
        "total_stars": 15,
        "merged_prs": 4,
        "total_forks": 2,
    }
    score = provider.calculate_normalized_score(stats)
    assert 0.0 < score < 100.0

    # 3. Mega-active developer saturates gracefully near 100
    mega_stats = {
        "public_repos": 150,
        "total_stars": 2000,
        "merged_prs": 500,
        "total_forks": 300,
    }
    mega_score = provider.calculate_normalized_score(mega_stats)
    assert 90.0 < mega_score <= 100.0


def test_leetcode_scoring_curve():
    provider = LeetCodeProvider()

    # 1. Zero stats
    assert provider.calculate_normalized_score({}) == 0.0

    # 2. Typical student profile
    stats = {
        "total_solved": 150,
        "easy_solved": 80,
        "medium_solved": 60,
        "hard_solved": 10,
        "contest_rating": 1650.0,
    }
    score = provider.calculate_normalized_score(stats)
    assert 0.0 < score < 100.0

    # 3. Grandmaster LeetCoder saturates gracefully
    mega_stats = {
        "total_solved": 1200,
        "easy_solved": 400,
        "medium_solved": 600,
        "hard_solved": 200,
        "contest_rating": 2400.0,
    }
    mega_score = provider.calculate_normalized_score(mega_stats)
    assert 95.0 < mega_score <= 100.0


def test_github_oauth_unconfigured_raises():
    with patch("app.services.platforms.github.settings.GITHUB_CLIENT_ID", ""):
        with patch("app.services.platforms.github.settings.GITHUB_CLIENT_SECRET", ""):
            with pytest.raises(OAuthNotConfiguredError):
                GitHubOAuthHelper.get_authorization_url(state="test_state")


def test_platform_registry_lookup():
    gh = get_platform_provider(PlatformType.GITHUB)
    assert isinstance(gh, GitHubProvider)

    lc = get_platform_provider(PlatformType.LEETCODE)
    assert isinstance(lc, LeetCodeProvider)

    with pytest.raises(ValueError):
        get_platform_provider("non_existent_platform")  # type: ignore


@pytest.mark.asyncio
async def test_leetcode_fetch_metrics_mocked():
    provider = LeetCodeProvider()

    mock_response_data = {
        "data": {
            "matchedUser": {
                "username": "coder123",
                "profile": {
                    "realName": "Jane Dev",
                    "userAvatar": "https://assets.leetcode.com/avatar.png",
                    "ranking": 12500,
                },
                "submitStatsGlobal": {
                    "acSubmissionNum": [
                        {"difficulty": "All", "count": 130},
                        {"difficulty": "Easy", "count": 70},
                        {"difficulty": "Medium", "count": 50},
                        {"difficulty": "Hard", "count": 10},
                    ]
                },
            },
            "userContestRanking": {
                "rating": 1720.5,
                "globalRanking": 8400,
                "totalParticipants": 95000,
                "topPercentage": 8.8,
            },
        }
    }

    mock_resp = AsyncMock()
    mock_resp.status_code = 200
    mock_resp.json = lambda: mock_response_data

    with patch("httpx.AsyncClient.post", return_value=mock_resp):
        with patch(
            "app.services.platforms.leetcode.get_cached_json", return_value=None
        ):
            with patch(
                "app.services.platforms.leetcode.set_cached_json", return_value=True
            ):
                metrics = await provider.fetch_metrics("coder123")

                assert metrics.username == "coder123"
                assert metrics.display_name == "Jane Dev"
                assert metrics.stats["easy_solved"] == 70
                assert metrics.stats["medium_solved"] == 50
                assert metrics.stats["hard_solved"] == 10
                assert metrics.stats["contest_rating"] == 1720.5
                assert metrics.normalized_score > 0.0
