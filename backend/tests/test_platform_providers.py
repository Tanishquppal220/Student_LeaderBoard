import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from httpx import AsyncClient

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

    # 2. Empty repos alone (without substantive code) yield 0 points
    assert provider.calculate_normalized_score({"public_repos": 50}) == 0.0

    # 3. Typical student profile with real code repos, external PRs, and active weeks
    stats = {
        "substantive_repos": 5,
        "external_merged_prs": 3,
        "active_weeks": 16,
        "pr_reviews": 2,
        "total_stars": 15,
        "total_forks": 2,
    }
    score = provider.calculate_normalized_score(stats)
    assert 0.0 < score < 100.0

    # 4. Mega-active open-source developer saturates gracefully near 100
    mega_stats = {
        "substantive_repos": 40,
        "external_merged_prs": 60,
        "active_weeks": 50,
        "pr_reviews": 30,
        "total_stars": 2000,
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


@pytest.mark.asyncio
async def test_github_list_repositories_unit():
    provider = GitHubProvider()
    mock_resp = MagicMock(spec=httpx.Response)
    mock_resp.status_code = 200
    mock_resp.json.return_value = [
        {
            "id": 101,
            "name": "ai-leaderboard",
            "full_name": "octocat/ai-leaderboard",
            "html_url": "https://github.com/octocat/ai-leaderboard",
            "description": "Leaderboard platform",
            "homepage": "https://demo.octocat.dev",
            "language": "Python",
            "topics": ["fastapi", "react"],
            "stargazers_count": 14,
            "forks_count": 2,
            "private": False,
            "fork": False,
            "default_branch": "main",
            "updated_at": "2026-12-01T10:00:00Z",
        }
    ]

    with (
        patch("httpx.AsyncClient.get", new=AsyncMock(return_value=mock_resp)),
        patch(
            "app.services.platforms.github.get_cached_json",
            new=AsyncMock(return_value=None),
        ),
        patch(
            "app.services.platforms.github.set_cached_json",
            new=AsyncMock(return_value=True),
        ),
    ):
        repos = await provider.list_repositories(username="octocat")

    assert len(repos) == 1
    assert repos[0]["name"] == "ai-leaderboard"
    assert repos[0]["homepage"] == "https://demo.octocat.dev"


@pytest.mark.asyncio
async def test_list_github_repos_endpoint(client: AsyncClient):
    import uuid

    suffix = uuid.uuid4().hex[:6]
    email = f"ghrepos.{suffix}@univ.edu"
    password = "Password123!"
    reg_num = f"2026{int(uuid.uuid4().int % 1000000):06d}"

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "GH Repos Student",
            "registration_number": reg_num,
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Unconnected GitHub returns connected=False
    empty_res = await client.get("/api/v1/platforms/github/repos", headers=headers)
    assert empty_res.status_code == 200
    assert empty_res.json() == {"connected": False, "username": None, "repos": []}

    # Set github_username on profile and mock provider list_repositories
    await client.put(
        "/api/v1/students/me",
        headers=headers,
        json={"github_username": "octocat"},
    )
    mock_repos = [
        {
            "id": 101,
            "name": "ai-leaderboard",
            "full_name": "octocat/ai-leaderboard",
            "html_url": "https://github.com/octocat/ai-leaderboard",
            "description": "Leaderboard platform",
            "homepage": "https://demo.octocat.dev",
            "language": "Python",
            "topics": ["fastapi", "react"],
            "stargazers_count": 14,
            "forks_count": 2,
            "private": False,
            "fork": False,
            "default_branch": "main",
            "updated_at": "2026-12-01T10:00:00Z",
        }
    ]

    with patch.object(
        GitHubProvider,
        "list_repositories",
        new=AsyncMock(return_value=mock_repos),
    ):
        repos_res = await client.get("/api/v1/platforms/github/repos", headers=headers)

    assert repos_res.status_code == 200
    data = repos_res.json()
    assert data["connected"] is True
    assert data["username"] == "octocat"
    assert len(data["repos"]) == 1
    assert data["repos"][0]["name"] == "ai-leaderboard"
    assert data["repos"][0]["homepage"] == "https://demo.octocat.dev"


@pytest.mark.asyncio
async def test_github_oauth_prevents_duplicate_account_across_students(
    client: AsyncClient,
):
    import uuid

    from app.services.platforms.base import PlatformMetrics

    async def register_and_login(prefix: str):
        suffix = uuid.uuid4().hex[:6]
        email = f"{prefix}.{suffix}@univ.edu"
        password = "Password123!"
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": password,
                "name": f"Student {prefix}",
                "registration_number": f"2026{int(uuid.uuid4().int % 1000000):06d}",
                "program": "BTech",
                "branch": "CSE",
                "batch": 2026,
            },
        )
        res = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    headers_a = await register_and_login("gh_dup_a")
    headers_b = await register_and_login("gh_dup_b")

    shared_handle = f"SharedHandle-{uuid.uuid4().hex[:6]}"
    shared_metrics = PlatformMetrics(
        platform=PlatformType.GITHUB,
        username=shared_handle,
        display_name="Shared Dev",
        avatar_url="https://avatars.githubusercontent.com/u/1",
        profile_url=f"https://github.com/{shared_handle}",
        stats={
            "substantive_repos": 3,
            "external_merged_prs": 2,
            "active_weeks": 10,
            "total_stars": 5,
            "total_forks": 1,
        },
        normalized_score=42.5,
    )

    with (
        patch("app.services.platforms.github.settings.GITHUB_CLIENT_ID", "test-client-id"),
        patch("app.services.platforms.github.settings.GITHUB_CLIENT_SECRET", "test-client-secret"),
        patch(
            "app.api.v1.platforms.GitHubOAuthHelper.exchange_code_for_token",
            new=AsyncMock(return_value="fake-oauth-token"),
        ),
        patch.object(
            GitHubProvider,
            "fetch_metrics",
            new=AsyncMock(return_value=shared_metrics),
        ),
    ):
        auth_a = await client.get("/api/v1/platforms/github/authorize", headers=headers_a)
        assert auth_a.status_code == 200
        state_a = auth_a.json()["state"]

        # Mismatched/missing OAuth state must be rejected
        bad_res = await client.post(
            "/api/v1/platforms/github/callback",
            headers=headers_a,
            json={"code": "oauth-code-a", "state": "wrong-state"},
        )
        assert bad_res.status_code == 400

        res_a = await client.post(
            "/api/v1/platforms/github/callback",
            headers=headers_a,
            json={"code": "oauth-code-a", "state": state_a},
        )
        assert res_a.status_code == 200

        auth_b = await client.get("/api/v1/platforms/github/authorize", headers=headers_b)
        assert auth_b.status_code == 200
        state_b = auth_b.json()["state"]

        res_b = await client.post(
            "/api/v1/platforms/github/callback",
            headers=headers_b,
            json={"code": "oauth-code-b", "state": state_b},
        )
        assert res_b.status_code == 409
        assert "already linked to another student" in res_b.json()["detail"].lower()


@pytest.mark.asyncio
async def test_platform_sync_sets_cooldown_only_after_success(client: AsyncClient):
    from app.core.redis import get_redis
    from app.services.platforms.base import PlatformMetrics
    from app.services.platforms.leetcode import LeetCodeProvider

    suffix = uuid.uuid4().hex[:6]
    email = f"sync_cd.{suffix}@univ.edu"
    password = "Password123!"
    reg = f"2026{int(uuid.uuid4().int % 1000000):06d}"
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "Sync Cooldown Student",
            "registration_number": reg,
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
        },
    )
    tok = (
        await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    handle = f"sync_lc_{suffix}"
    metrics = PlatformMetrics(
        platform=PlatformType.LEETCODE,
        username=handle,
        display_name="Sync Coder",
        avatar_url=None,
        profile_url=f"https://leetcode.com/{handle}/",
        stats={"total_solved": 120, "easy_solved": 70, "medium_solved": 40, "hard_solved": 10},
        normalized_score=64.0,
    )

    with patch.object(
        LeetCodeProvider,
        "fetch_metrics",
        new=AsyncMock(return_value=metrics),
    ):
        conn_res = await client.post(
            "/api/v1/platforms/leetcode/connect",
            headers=headers,
            json={"username": handle},
        )
        assert conn_res.status_code == 200

    # Clear connect cooldown so only sync behavior is tested
    student_id = (await client.get("/api/v1/students/me", headers=headers)).json()["id"]
    redis_client = await get_redis()
    await redis_client.delete(f"cooldown:sync:{student_id}:leetcode")

    with patch.object(
        LeetCodeProvider,
        "fetch_metrics",
        new=AsyncMock(side_effect=[RuntimeError("LeetCode upstream 503"), metrics]),
    ):
        # 1. Upstream failure -> 502, must NOT activate 1-hour cooldown
        fail_res = await client.post("/api/v1/platforms/leetcode/sync", headers=headers)
        assert fail_res.status_code == 502

        # 2. Immediate retry succeeds -> 200 and activates cooldown
        ok_res = await client.post("/api/v1/platforms/leetcode/sync", headers=headers)
        assert ok_res.status_code == 200

        # 3. Third immediate call is rate-limited -> 429
        cd_res = await client.post("/api/v1/platforms/leetcode/sync", headers=headers)
        assert cd_res.status_code == 429
