import logging
import math
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import httpx

from app.core.config import settings
from app.core.redis import get_cached_json, set_cached_json
from app.models.connected_account import PlatformType
from app.services.platforms.base import BasePlatformProvider, PlatformMetrics

logger = logging.getLogger(__name__)


class OAuthNotConfiguredError(Exception):
    """Raised when GitHub OAuth keys are missing in the application configuration."""

    pass


class GitHubOAuthHelper:
    """Helper for GitHub OAuth 2.0 authorization code exchange flow."""

    @staticmethod
    def is_configured() -> bool:
        return bool(settings.GITHUB_CLIENT_ID and settings.GITHUB_CLIENT_SECRET)

    @classmethod
    def get_authorization_url(cls, state: str) -> str:
        if not cls.is_configured():
            raise OAuthNotConfiguredError(
                "GitHub OAuth is not configured. Please set GITHUB_CLIENT_ID and "
                "GITHUB_CLIENT_SECRET in the root .env file."
            )

        params = {
            "client_id": settings.GITHUB_CLIENT_ID,
            "redirect_uri": settings.GITHUB_REDIRECT_URI,
            "scope": "read:user,repo:status",
            "state": state,
        }
        return f"https://github.com/login/oauth/authorize?{urlencode(params)}"

    @classmethod
    async def exchange_code_for_token(cls, code: str) -> str:
        if not cls.is_configured():
            raise OAuthNotConfiguredError(
                "GitHub OAuth is not configured. Please set GITHUB_CLIENT_ID and "
                "GITHUB_CLIENT_SECRET in the root .env file."
            )

        url = "https://github.com/login/oauth/access_token"
        payload = {
            "client_id": settings.GITHUB_CLIENT_ID,
            "client_secret": settings.GITHUB_CLIENT_SECRET,
            "code": code,
            "redirect_uri": settings.GITHUB_REDIRECT_URI,
        }
        headers = {"Accept": "application/json"}

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json=payload, headers=headers)
            if resp.status_code != 200:
                raise ValueError(f"GitHub token exchange failed: {resp.text}")

            data = resp.json()
            if "error" in data:
                raise ValueError(
                    f"GitHub OAuth error: {data.get('error_description', data['error'])}"
                )

            token = data.get("access_token")
            if not token:
                raise ValueError("No access token in GitHub OAuth response")
            return token


class GitHubProvider(BasePlatformProvider):
    """Platform provider for GitHub metrics and scoring."""

    platform_type = PlatformType.GITHUB

    def calculate_normalized_score(self, stats: Dict[str, Any]) -> float:
        """
        Anti-gaming logarithmic saturation formula for GitHub:
        RawPoints = (repos * 2) + (stars * 5) + (merged_prs * 8) + (forks * 2)
        Score = 100 * (1 - e^(-RawPoints / 150))
        """
        public_repos = float(stats.get("public_repos", 0))
        total_stars = float(stats.get("total_stars", 0))
        merged_prs = float(stats.get("merged_prs", 0))
        total_forks = float(stats.get("total_forks", 0))

        raw_points = (
            (public_repos * 2.0)
            + (total_stars * 5.0)
            + (merged_prs * 8.0)
            + (total_forks * 2.0)
        )

        if raw_points <= 0.0:
            return 0.0

        # Saturation constant K = 150.0
        score = 100.0 * (1.0 - math.exp(-raw_points / 150.0))
        return round(min(100.0, max(0.0, score)), 2)

    async def fetch_metrics(
        self, username: Optional[str] = None, access_token: Optional[str] = None
    ) -> PlatformMetrics:
        """Fetch GitHub metrics via authenticated token or public user handle with Redis caching."""
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "StudentLeaderboard/1.0",
        }
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"

        cache_key = f"platform:github:{username.lower()}" if username else None
        if cache_key and not access_token:
            cached = await get_cached_json(cache_key)
            if cached:
                return PlatformMetrics(**cached)

        async with httpx.AsyncClient(timeout=10.0) as client:
            # 1. Fetch user profile
            user_url = (
                "https://api.github.com/user"
                if (access_token and not username)
                else f"https://api.github.com/users/{username}"
            )
            user_resp = await client.get(user_url, headers=headers)

            if user_resp.status_code == 404:
                raise ValueError(f"GitHub user '{username}' was not found.")
            elif user_resp.status_code == 401:
                raise ValueError("Invalid GitHub access token or unauthorized.")
            elif user_resp.status_code == 403:
                # Rate limit hit
                if cache_key:
                    cached = await get_cached_json(cache_key)
                    if cached:
                        return PlatformMetrics(**cached)
                logger.warning("GitHub rate limit reached while querying %s", username)
                raise ValueError(
                    "GitHub API rate limit exceeded. Please connect via OAuth for 5,000 req/hr quota."
                )

            user_data = user_resp.json()
            resolved_username = user_data.get("login", username or "")
            display_name = user_data.get("name")
            avatar_url = user_data.get("avatar_url")
            profile_url = user_data.get(
                "html_url", f"https://github.com/{resolved_username}"
            )
            public_repos = user_data.get("public_repos", 0)
            followers = user_data.get("followers", 0)

            # 2. Fetch repos for stars & forks
            repos_url = f"https://api.github.com/users/{resolved_username}/repos?per_page=100&sort=updated"
            total_stars = 0
            total_forks = 0
            try:
                repos_resp = await client.get(repos_url, headers=headers)
                if repos_resp.status_code == 200:
                    repos_list = repos_resp.json()
                    for repo in repos_list:
                        if not repo.get("fork", False):  # count only original repos
                            total_stars += repo.get("stargazers_count", 0)
                            total_forks += repo.get("forks_count", 0)
            except Exception as e:
                logger.warning("Could not fetch repos for %s: %s", resolved_username, e)

            # 3. Fetch merged PRs count via Search API
            merged_prs = 0
            try:
                pr_search_url = f"https://api.github.com/search/issues?q=author:{resolved_username}+type:pr+is:merged"
                pr_resp = await client.get(pr_search_url, headers=headers)
                if pr_resp.status_code == 200:
                    merged_prs = pr_resp.json().get("total_count", 0)
            except Exception as e:
                logger.warning(
                    "Could not fetch merged PRs for %s: %s", resolved_username, e
                )

            stats = {
                "public_repos": public_repos,
                "total_stars": total_stars,
                "total_forks": total_forks,
                "merged_prs": merged_prs,
                "followers": followers,
            }

            normalized_score = self.calculate_normalized_score(stats)

            result = PlatformMetrics(
                platform=PlatformType.GITHUB,
                username=resolved_username,
                display_name=display_name,
                avatar_url=avatar_url,
                profile_url=profile_url,
                stats=stats,
                normalized_score=normalized_score,
            )

            # Cache in Redis (24-hour TTL)
            await set_cached_json(
                f"platform:github:{resolved_username.lower()}",
                result.model_dump(),
                ttl_seconds=86400,
            )
            return result

    async def list_repositories(
        self,
        username: Optional[str] = None,
        access_token: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Fetch recent repositories for an authenticated or public GitHub user."""
        if not username and not access_token:
            raise ValueError("Either a GitHub username or access token is required.")

        cache_key = (
            f"platform:github:repos:{username.lower()}"
            if (username and not access_token)
            else None
        )
        if cache_key:
            cached = await get_cached_json(cache_key)
            if isinstance(cached, list):
                return cached

        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "StudentLeaderboard/1.0",
        }
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
            url = (
                f"https://api.github.com/user/repos"
                f"?per_page={limit}&sort=updated&affiliation=owner,collaborator"
            )
        else:
            url = f"https://api.github.com/users/{username}/repos?per_page={limit}&sort=updated"

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code == 404:
                raise ValueError(f"GitHub user '{username}' was not found.")
            if resp.status_code == 401:
                raise ValueError("GitHub access token expired or unauthorized.")
            if resp.status_code == 403:
                raise ValueError(
                    "GitHub API rate limit exceeded while listing repositories."
                )
            if resp.status_code != 200:
                raise ValueError(
                    f"GitHub API returned HTTP {resp.status_code} while listing repositories."
                )

            raw_repos = resp.json()
            repos: List[Dict[str, Any]] = []
            for r in raw_repos:
                repos.append(
                    {
                        "id": int(r.get("id", 0)),
                        "name": r.get("name", ""),
                        "full_name": r.get("full_name", ""),
                        "html_url": r.get("html_url", ""),
                        "description": r.get("description"),
                        "homepage": r.get("homepage") or None,
                        "language": r.get("language"),
                        "topics": r.get("topics") or [],
                        "stargazers_count": int(r.get("stargazers_count", 0)),
                        "forks_count": int(r.get("forks_count", 0)),
                        "private": bool(r.get("private", False)),
                        "fork": bool(r.get("fork", False)),
                        "default_branch": r.get("default_branch", "main"),
                        "updated_at": r.get("updated_at"),
                    }
                )

            # Put public non-fork repositories first
            repos.sort(
                key=lambda item: (
                    item["private"],
                    item["fork"],
                    -item["stargazers_count"],
                )
            )

            if cache_key:
                await set_cached_json(cache_key, repos, ttl_seconds=300)

            return repos
