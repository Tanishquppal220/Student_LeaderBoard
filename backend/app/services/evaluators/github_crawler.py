import asyncio
import logging
import os
import random
import re
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

import httpx

logger = logging.getLogger(__name__)

StageCallback = Optional[Callable[[str, str, Dict[str, Any]], Awaitable[None]]]

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class GitHubCrawlError(Exception):
    """Structured error raised when a GitHub repository cannot be crawled."""

    def __init__(
        self,
        message: str,
        error_type: str = "api_error",
        status_code: Optional[int] = None,
        retryable: bool = False,
        repo_url: Optional[str] = None,
    ):
        super().__init__(message)
        self.message = message
        self.error_type = error_type
        self.status_code = status_code
        self.retryable = retryable
        self.repo_url = repo_url

    def to_dict(self) -> Dict[str, Any]:
        return {
            "message": self.message,
            "error_type": self.error_type,
            "status_code": self.status_code,
            "retryable": self.retryable,
            "repo_url": self.repo_url,
        }

EXCLUDED_PATH_SEGMENTS = {
    "node_modules",
    ".git",
    "venv",
    ".venv",
    "env",
    ".env",
    "dist",
    "build",
    "target",
    "out",
    ".next",
    ".nuxt",
    "vendor",
    "__pycache__",
    ".idea",
    ".vscode",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
}

EXCLUDED_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".ico",
    ".svg",
    ".mp4",
    ".webm",
    ".zip",
    ".tar",
    ".gz",
    ".pdf",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".map",
    ".min.js",
    ".min.css",
    ".lock",
    ".bin",
    ".exe",
}

EXCLUDED_FILENAMES = {
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "uv.lock",
    "cargo.lock",
    "composer.lock",
}


class GitHubCrawler:
    """
    Zero-disk GitHub repository crawler that inspects architectural structure
    in a single HTTP call to the Git Trees API (<300ms, 0 disk I/O).
    """

    def __init__(
        self,
        github_pat: Optional[str] = None,
        max_attempts: int = 3,
        base_delay: float = 0.75,
        max_jitter: float = 0.5,
    ):
        self.github_pat = (
            github_pat or os.getenv("GITHUB_PAT_1") or os.getenv("GITHUB_TOKEN")
        )
        self.max_attempts = max(1, max_attempts)
        self.base_delay = max(0.0, base_delay)
        self.max_jitter = max(0.0, max_jitter)

    @staticmethod
    def parse_repo_url(url: Optional[str]) -> Optional[Tuple[str, str]]:
        """Extract (owner, repo) from GitHub URL."""
        if not url:
            return None
        clean_url = url.strip().rstrip("/")
        if clean_url.endswith(".git"):
            clean_url = clean_url[:-4]

        # Match github.com/owner/repo
        match = re.search(
            r"github\.com[/:]([a-zA-Z0-9_\.-]+)/([a-zA-Z0-9_\.-]+)", clean_url
        )
        if match:
            return match.group(1), match.group(2)
        return None

    @staticmethod
    def is_pruned(path: str) -> bool:
        """Determines if a path should be skipped (vendor, build, binary, lockfile)."""
        lower = path.lower()
        parts = lower.replace("\\", "/").split("/")
        if any(seg in EXCLUDED_PATH_SEGMENTS for seg in parts):
            return True

        filename = parts[-1]
        if filename in EXCLUDED_FILENAMES:
            return True

        _, ext = os.path.splitext(filename)
        if ext in EXCLUDED_EXTENSIONS:
            return True

        return False

    def filter_and_prune_tree(self, tree_items: List[Dict[str, Any]]) -> List[str]:
        """Filters out blobs that are vendor, build, or binary artifacts."""
        filtered = []
        for item in tree_items:
            # item type == 'blob' is a file
            if item.get("type") == "blob":
                path = item.get("path", "")
                if path and not self.is_pruned(path):
                    filtered.append(path)
        return filtered

    @staticmethod
    def detect_architectural_signals(paths: List[str]) -> Dict[str, bool]:
        """Detect key architectural signals from repository file manifest."""
        lower_paths = [p.lower() for p in paths]

        has_docker = any(
            "dockerfile" in p or "docker-compose" in p or "containerfile" in p
            for p in lower_paths
        )
        has_tests = any(
            p.startswith("test")
            or "/test" in p
            or "__tests__" in p
            or p.endswith("_test.py")
            or p.endswith("test.ts")
            or p.endswith("spec.ts")
            or p.endswith("test.js")
            or "pytest.ini" in p
            for p in lower_paths
        )
        has_database = any(
            "alembic" in p
            or "prisma" in p
            or "migrations" in p
            or p.endswith(".sql")
            or "models.py" in p
            or "/models/" in p
            or "/entities/" in p
            for p in lower_paths
        )
        has_ci_cd = any(
            ".github/workflows" in p or ".gitlab-ci.yml" in p for p in lower_paths
        )
        has_documentation = any(
            "readme.md" in p or p.startswith("docs/") or "architecture" in p
            for p in lower_paths
        )
        has_environment = any(
            ".env.example" in p or ".env.template" in p or "docker.env" in p
            for p in lower_paths
        )

        return {
            "has_docker": has_docker,
            "has_tests": has_tests,
            "has_database": has_database,
            "has_ci_cd": has_ci_cd,
            "has_documentation": has_documentation,
            "has_environment": has_environment,
        }

    @staticmethod
    def select_top_sample_files(paths: List[str]) -> List[str]:
        """Select up to 5 strategic architectural files to sample without exceeding context budget."""
        selected: List[str] = []

        def _find_match(patterns: List[str]) -> Optional[str]:
            for p in paths:
                lower = p.lower()
                for pat in patterns:
                    if pat.lower() in lower and p not in selected:
                        return p
            return None

        # 1. Project Manifest
        manifest = _find_match(
            [
                "package.json",
                "pyproject.toml",
                "cargo.toml",
                "go.mod",
                "pom.xml",
                "requirements.txt",
            ]
        )
        if manifest:
            selected.append(manifest)

        # 2. Database Schema or Entities
        schema = _find_match(
            ["schema.prisma", "models.py", "/models/", "/entities/", "schema.sql"]
        )
        if schema:
            selected.append(schema)

        # 3. Main Router / API Controller
        router = _find_match(
            [
                "main.py",
                "app.py",
                "server.ts",
                "index.ts",
                "/routes/",
                "/api/",
                "/controllers/",
            ]
        )
        if router:
            selected.append(router)

        # 4. Core Business Logic or Service
        service = _find_match(
            ["/services/", "/core/", "/lib/", "service.py", "service.ts"]
        )
        if service:
            selected.append(service)

        # 5. Sample Unit Test
        test_file = _find_match(
            ["test_", "_test.py", ".spec.ts", ".test.ts", ".test.js"]
        )
        if test_file:
            selected.append(test_file)

        # Fill remaining slots with root files if under 5
        for p in paths:
            if len(selected) >= 5:
                break
            if (
                p not in selected
                and "/" not in p
                and p.endswith((".py", ".ts", ".js", ".go", ".rs"))
            ):
                selected.append(p)

        return selected[:5]

    @staticmethod
    def find_readme_file(paths: List[str]) -> Optional[str]:
        """Locate the mandatory repository README file, preferring root-level README.md."""
        root_candidates = ("readme.md", "readme.mdx", "readme.rst", "readme.txt", "readme")
        for candidate in root_candidates:
            for p in paths:
                if p.lower() == candidate:
                    return p
        for p in paths:
            lower = p.lower()
            if lower.endswith("/readme.md") or lower.endswith("/readme.mdx"):
                return p
        return None

    @staticmethod
    def _is_rate_limit_response(response: httpx.Response) -> bool:
        if response.status_code == 429:
            return True
        if response.status_code == 403:
            remaining = response.headers.get("X-RateLimit-Remaining", "")
            body_lower = (response.text or "").lower()
            return remaining == "0" or "rate limit" in body_lower
        return False

    @staticmethod
    def _build_http_error(
        response: httpx.Response, repo_url: str, target_label: str
    ) -> GitHubCrawlError:
        status = response.status_code
        if status == 404:
            return GitHubCrawlError(
                message=(
                    f"GitHub repository or resource not found (HTTP 404) while fetching {target_label}. "
                    "Verify the URL is correct and the repository is public."
                ),
                error_type="not_found",
                status_code=404,
                retryable=False,
                repo_url=repo_url,
            )
        if GitHubCrawler._is_rate_limit_response(response):
            return GitHubCrawlError(
                message=(
                    f"GitHub API rate limit exceeded (HTTP {status}) while fetching {target_label}. "
                    "Please retry shortly or configure a GITHUB_TOKEN."
                ),
                error_type="rate_limited",
                status_code=status,
                retryable=True,
                repo_url=repo_url,
            )
        if status in (401, 403):
            return GitHubCrawlError(
                message=(
                    f"GitHub denied access (HTTP {status}) while fetching {target_label}. "
                    "Ensure the repository is public and accessible."
                ),
                error_type="forbidden",
                status_code=status,
                retryable=False,
                repo_url=repo_url,
            )
        retryable = status in RETRYABLE_STATUS_CODES
        return GitHubCrawlError(
            message=f"GitHub API returned HTTP {status} while fetching {target_label}.",
            error_type="api_error",
            status_code=status,
            retryable=retryable,
            repo_url=repo_url,
        )

    async def _request_with_retry(
        self,
        client: httpx.AsyncClient,
        url: str,
        headers: Dict[str, str],
        repo_url: str,
        target_label: str,
        stage_callback: StageCallback = None,
    ) -> httpx.Response:
        """Execute an HTTP GET with exponential backoff and random jitter on transient failures."""
        last_error: Optional[GitHubCrawlError] = None

        for attempt in range(1, self.max_attempts + 1):
            try:
                response = await client.get(url, headers=headers)
                if response.status_code == 200:
                    return response

                err = self._build_http_error(response, repo_url, target_label)
                if not err.retryable or attempt >= self.max_attempts:
                    raise err
                last_error = err

            except GitHubCrawlError:
                raise
            except (httpx.TimeoutException, httpx.RequestError) as exc:
                err = GitHubCrawlError(
                    message=f"Network error while contacting GitHub ({target_label}): {exc}",
                    error_type="network_error",
                    status_code=None,
                    retryable=True,
                    repo_url=repo_url,
                )
                if attempt >= self.max_attempts:
                    raise err from exc
                last_error = err

            delay = self.base_delay * (2 ** (attempt - 1)) + random.uniform(
                0.0, self.max_jitter
            )
            logger.warning(
                "⏳ [GITHUB RETRY] %s attempt %d/%d failed (%s). Retrying in %.2fs (with jitter)...",
                target_label,
                attempt,
                self.max_attempts,
                last_error.message if last_error else "unknown error",
                delay,
            )
            if stage_callback:
                await stage_callback(
                    "CRAWLING_RETRY",
                    f"Retrying GitHub ({attempt}/{self.max_attempts}) after transient error...",
                    {
                        "attempt": attempt,
                        "max_attempts": self.max_attempts,
                        "delay_seconds": round(delay, 2),
                        "target": target_label,
                    },
                )
            await asyncio.sleep(delay)

        raise last_error or GitHubCrawlError(
            message=f"GitHub request failed for {target_label} after {self.max_attempts} attempts.",
            error_type="api_error",
            retryable=False,
            repo_url=repo_url,
        )

    async def crawl_repository(
        self,
        github_url: str,
        stage_callback: StageCallback = None,
    ) -> Dict[str, Any]:
        """
        Executes zero-disk crawling of a GitHub repository.
        Returns architectural signals, file count, and sampled code contents.
        Raises GitHubCrawlError if the repository cannot be inspected (no synthetic fallback).
        """
        parsed = self.parse_repo_url(github_url)
        if not parsed:
            msg = f"Invalid GitHub repository URL: '{github_url}'. Expected format https://github.com/owner/repo."
            logger.error("❌ [GITHUB ERROR] %s", msg)
            raise GitHubCrawlError(
                message=msg,
                error_type="invalid_url",
                status_code=None,
                retryable=False,
                repo_url=github_url,
            )

        owner, repo = parsed
        headers = {"Accept": "application/vnd.github.v3+json"}
        if self.github_pat:
            headers["Authorization"] = f"Bearer {self.github_pat}"

        logger.info("🕷️ [GITHUB CRAWL] Starting zero-disk crawl for %s/%s", owner, repo)
        if stage_callback:
            await stage_callback(
                "CRAWLING_REPO",
                f"Connecting to GitHub API for {owner}/{repo}...",
                {"owner": owner, "repo": repo},
            )

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # 1. Fetch repo metadata to get default branch
                repo_res = await self._request_with_retry(
                    client=client,
                    url=f"https://api.github.com/repos/{owner}/{repo}",
                    headers=headers,
                    repo_url=github_url,
                    target_label=f"repository metadata ({owner}/{repo})",
                    stage_callback=stage_callback,
                )

                repo_info = repo_res.json()
                default_branch = repo_info.get("default_branch", "main")
                logger.info(
                    "🌿 [GITHUB META] %s/%s default_branch=%s stars=%s",
                    owner,
                    repo,
                    default_branch,
                    repo_info.get("stargazers_count", 0),
                )

                # 2. Fetch entire git tree in 1 single call
                tree_res = await self._request_with_retry(
                    client=client,
                    url=f"https://api.github.com/repos/{owner}/{repo}/git/trees/{default_branch}?recursive=1",
                    headers=headers,
                    repo_url=github_url,
                    target_label=f"git tree ({owner}/{repo}@{default_branch})",
                    stage_callback=stage_callback,
                )

                tree_data = tree_res.json()
                raw_items = tree_data.get("tree", [])

                # 3. Filter and prune
                filtered_paths = self.filter_and_prune_tree(raw_items)
                if not filtered_paths:
                    raise GitHubCrawlError(
                        message=f"Repository {owner}/{repo} contains no inspectable source files.",
                        error_type="empty_repo",
                        status_code=None,
                        retryable=False,
                        repo_url=github_url,
                    )

                signals = self.detect_architectural_signals(filtered_paths)
                readme_path = self.find_readme_file(filtered_paths)
                if not readme_path:
                    raise GitHubCrawlError(
                        message=(
                            f"Repository {owner}/{repo} does not contain a README file (e.g. README.md). "
                            "A README explaining what the project does and its architecture is mandatory for AI review."
                        ),
                        error_type="missing_readme",
                        status_code=None,
                        retryable=False,
                        repo_url=github_url,
                    )

                code_files = [
                    p
                    for p in self.select_top_sample_files(filtered_paths)
                    if p != readme_path
                ]
                selected_files = [readme_path] + code_files[:5]

                logger.info(
                    "📘 [GITHUB README] Mandatory README located for %s/%s: %s",
                    owner,
                    repo,
                    readme_path,
                )
                logger.info(
                    "🌳 [GITHUB TREE] %s/%s: %d raw entries -> %d source files | signals=%s",
                    owner,
                    repo,
                    len(raw_items),
                    len(filtered_paths),
                    signals,
                )
                logger.info(
                    "📂 [GITHUB SAMPLES] Selected %d files (README + code) for %s/%s: %s",
                    len(selected_files),
                    owner,
                    repo,
                    selected_files,
                )
                if stage_callback:
                    await stage_callback(
                        "SAMPLING_FILES",
                        f"Inspecting mandatory README + {len(selected_files) - 1} key code files...",
                        {
                            "file_count": len(filtered_paths),
                            "sampled_files": selected_files,
                            "signals": signals,
                            "readme_file": readme_path,
                        },
                    )

                # 4. Fetch content for mandatory README + top code files capped at 80KB
                samples: Dict[str, str] = {}
                total_bytes = 0
                max_bytes = 80000
                readme_max_bytes = 15000

                for path in selected_files:
                    if total_bytes >= max_bytes:
                        break
                    raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{default_branch}/{path}"
                    f_res = await self._request_with_retry(
                        client=client,
                        url=raw_url,
                        headers={},
                        repo_url=github_url,
                        target_label=f"file '{path}'",
                        stage_callback=stage_callback,
                    )
                    content = f_res.text
                    if path == readme_path and not content.strip():
                        raise GitHubCrawlError(
                            message=(
                                f"Repository {owner}/{repo} has an empty '{readme_path}'. "
                                "Please add meaningful project documentation in your README before submitting."
                            ),
                            error_type="missing_readme",
                            status_code=None,
                            retryable=False,
                            repo_url=github_url,
                        )
                    allowed = max_bytes - total_bytes
                    if path == readme_path:
                        allowed = min(allowed, readme_max_bytes)
                    if len(content) > allowed:
                        content = content[:allowed] + "\n... [truncated]"
                    samples[path] = content
                    total_bytes += len(content)

                logger.info(
                    "📥 [GITHUB FILES] Fetched %d/%d sampled files (%d bytes) for %s/%s",
                    len(samples),
                    len(selected_files),
                    total_bytes,
                    owner,
                    repo,
                )

                return {
                    "owner": owner,
                    "repo": repo,
                    "branch": default_branch,
                    "file_count": len(filtered_paths),
                    "signals": signals,
                    "sampled_files": list(samples.keys()),
                    "samples": samples,
                }

        except GitHubCrawlError as exc:
            logger.error(
                "❌ [GITHUB ERROR] %s/%s (%s, status=%s): %s",
                owner,
                repo,
                exc.error_type,
                exc.status_code,
                exc.message,
            )
            raise
        except Exception as exc:
            logger.error(
                "❌ [GITHUB ERROR] Unexpected crawl failure for %s/%s: %s",
                owner,
                repo,
                exc,
                exc_info=True,
            )
            raise GitHubCrawlError(
                message=f"Unexpected error crawling GitHub repository {owner}/{repo}: {exc}",
                error_type="api_error",
                status_code=None,
                retryable=False,
                repo_url=github_url,
            ) from exc
