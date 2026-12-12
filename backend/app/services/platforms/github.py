import logging
import math
import os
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
        Anti-gaming saturation formula prioritizing genuine engineering & consistency:
        - Excludes empty/trivial boilerplate repos (relies on substantive_repos >= 10KB w/ language)
        - Excludes self-merged PRs (relies on external_merged_prs into third-party/org repos)
        - Rewards semester-wide active weeks and code review participation
        - Applies logarithmic dampening to stars & forks to resist star rings
        """
        external_merged_prs = max(
            0.0, float(stats.get("external_merged_prs", 0) or 0)
        )
        substantive_repos = max(
            0.0, float(stats.get("substantive_repos", 0) or 0)
        )
        active_weeks = min(
            52.0, max(0.0, float(stats.get("active_weeks", 0) or 0))
        )
        pr_reviews = max(0.0, float(stats.get("pr_reviews", 0) or 0))
        total_stars = max(0.0, float(stats.get("total_stars", 0) or 0))
        total_forks = max(0.0, float(stats.get("total_forks", 0) or 0))

        raw_points = (
            (external_merged_prs * 12.0)
            + (substantive_repos * 6.0)
            + (active_weeks * 2.5)
            + (pr_reviews * 4.0)
            + (math.log1p(total_stars) * 10.0)
            + (math.log1p(total_forks) * 5.0)
        )

        if raw_points <= 0.0:
            return 0.0

        # Saturation constant K = 150.0
        score = 100.0 * (1.0 - math.exp(-raw_points / 150.0))
        return round(min(100.0, max(0.0, score)), 2)

    async def _fetch_graphql_contributions(
        self,
        client: httpx.AsyncClient,
        username: str,
        token: str,
    ) -> Dict[str, int]:
        """Fetch verified contribution calendar metrics (active weeks, commits, PR reviews)."""
        query = """
        query($login: String!) {
          user(login: $login) {
            contributionsCollection {
              totalCommitContributions
              totalPullRequestReviewContributions
              restrictedContributionsCount
              contributionCalendar {
                weeks {
                  contributionDays {
                    contributionCount
                  }
                }
              }
            }
          }
        }
        """
        graphql_headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "StudentLeaderboard/1.0",
        }
        try:
            resp = await client.post(
                "https://api.github.com/graphql",
                json={"query": query, "variables": {"login": username}},
                headers=graphql_headers,
            )
            if resp.status_code != 200:
                return {}
            data = resp.json()
            coll = (
                (data.get("data") or {})
                .get("user", {})
                .get("contributionsCollection")
                or {}
            )
            weeks = (coll.get("contributionCalendar") or {}).get("weeks") or []
            active_weeks = sum(
                1
                for w in weeks
                if sum(int(d.get("contributionCount", 0) or 0) for d in w.get("contributionDays", []))
                > 0
            )
            total_commits = int(coll.get("totalCommitContributions", 0) or 0) + int(
                coll.get("restrictedContributionsCount", 0) or 0
            )
            pr_reviews = int(coll.get("totalPullRequestReviewContributions", 0) or 0)
            return {
                "active_weeks": active_weeks,
                "total_commits": total_commits,
                "pr_reviews": pr_reviews,
            }
        except Exception as exc:
            logger.warning("Could not fetch GitHub GraphQL contributions for %s: %s", username, e_msg := exc)
            _ = e_msg
            return {}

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

            # 2. Fetch repos and retain only substantive non-fork code repositories
            repos_url = f"https://api.github.com/users/{resolved_username}/repos?per_page=100&sort=updated"
            substantive_repos = 0
            total_stars = 0
            total_forks = 0
            repos_resp = await client.get(repos_url, headers=headers)
            if repos_resp.status_code == 403:
                raise ValueError("GitHub API rate limit exceeded while fetching repositories.")
            if repos_resp.status_code != 200:
                raise ValueError(
                    f"GitHub repositories API returned HTTP {repos_resp.status_code}."
                )
            for repo in repos_resp.json():
                if repo.get("fork", False):
                    continue
                repo_size_kb = int(repo.get("size", 0) or 0)
                has_language = bool(repo.get("language"))
                # Ignore empty skeletons / placeholder repos (< 10 KB or no code)
                if repo_size_kb >= 10 and has_language:
                    substantive_repos += 1
                    total_stars += int(repo.get("stargazers_count", 0) or 0)
                    total_forks += int(repo.get("forks_count", 0) or 0)

            # 3. Fetch EXTERNAL merged PRs (excludes self-merged PRs on own repos)
            external_merged_prs = 0
            pr_search_url = (
                f"https://api.github.com/search/issues"
                f"?q=author:{resolved_username}+type:pr+is:merged+-user:{resolved_username}"
            )
            pr_resp = await client.get(pr_search_url, headers=headers)
            if pr_resp.status_code == 403:
                raise ValueError("GitHub Search API rate limit exceeded while fetching merged PRs.")
            if pr_resp.status_code != 200:
                raise ValueError(
                    f"GitHub PR search API returned HTTP {pr_resp.status_code}."
                )
            external_merged_prs = int(pr_resp.json().get("total_count", 0) or 0)

            # 4. Fetch contribution calendar & review signals via GraphQL when token available
            graphql_token = (
                access_token or os.getenv("GITHUB_PAT_1") or os.getenv("GITHUB_TOKEN")
            )
            graphql_stats: Dict[str, int] = {}
            if graphql_token and resolved_username:
                graphql_stats = await self._fetch_graphql_contributions(
                    client, resolved_username, graphql_token
                )

            stats = {
                "public_repos": public_repos,
                "substantive_repos": substantive_repos,
                "external_merged_prs": external_merged_prs,
                "merged_prs": external_merged_prs,
                "active_weeks": graphql_stats.get("active_weeks", 0),
                "pr_reviews": graphql_stats.get("pr_reviews", 0),
                "total_commits": graphql_stats.get("total_commits", 0),
                "total_stars": total_stars,
                "total_forks": total_forks,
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
