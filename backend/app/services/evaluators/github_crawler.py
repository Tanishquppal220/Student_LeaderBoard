import ast
import asyncio
import logging
import os
import random
import re
from datetime import datetime
from typing import Any, Awaitable, Callable, Dict, List, Mapping, Optional, Tuple

import httpx

logger = logging.getLogger(__name__)


def _parse_iso_dt(value: Any) -> Optional[datetime]:
    """Parse GitHub ISO-8601 UTC timestamps safely."""
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None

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
    def extract_ast_signals(
        sampled_files: Optional[Mapping[str, str]],
    ) -> Dict[str, Any]:
        """
        Safely parse sampled Python source files using `ast` to extract structural
        code-quality signals (counts, docstring/type coverage, error handling,
        imported libraries, symbol names, and docstrings). Syntax errors are skipped.
        """
        python_files_analyzed = 0
        python_files_skipped = 0
        function_count = 0
        async_function_count = 0
        class_count = 0
        try_except_count = 0

        documentable_count = 0
        documented_count = 0
        module_docstrings_present = 0

        annotatable_slots = 0
        annotated_slots = 0

        imported_libs_set = set()
        symbol_names: List[str] = []
        seen_symbols = set()
        docstrings: List[str] = []

        def _add_symbol(name: str) -> None:
            if name and name not in seen_symbols and len(symbol_names) < 100:
                seen_symbols.add(name)
                symbol_names.append(name)

        def _add_docstring(doc: Optional[str]) -> None:
            if doc:
                cleaned = " ".join(doc.strip().split())
                if cleaned and len(docstrings) < 50:
                    docstrings.append(cleaned[:400])

        try_node_types: Tuple[type, ...] = (
            (ast.Try, ast.TryStar) if hasattr(ast, "TryStar") else (ast.Try,)
        )

        for path, content in (sampled_files or {}).items():
            if not isinstance(path, str) or not isinstance(content, str):
                continue
            if not path.lower().endswith(".py"):
                continue

            source = content
            tree: Optional[ast.Module] = None
            try:
                tree = ast.parse(source)
            except (SyntaxError, ValueError):
                truncated_suffix = "\n... [truncated]"
                if source.endswith(truncated_suffix):
                    try:
                        tree = ast.parse(source.removesuffix(truncated_suffix))
                    except (SyntaxError, ValueError):
                        tree = None
            if tree is None:
                python_files_skipped += 1
                continue

            python_files_analyzed += 1
            module_doc = ast.get_docstring(tree)
            if module_doc:
                module_docstrings_present += 1
                _add_docstring(module_doc)

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top_pkg = (alias.name or "").split(".")[0].strip()
                        if top_pkg:
                            imported_libs_set.add(top_pkg)
                elif isinstance(node, ast.ImportFrom):
                    if node.level == 0 and node.module:
                        top_pkg = node.module.split(".")[0].strip()
                        if top_pkg:
                            imported_libs_set.add(top_pkg)
                elif isinstance(node, ast.ClassDef):
                    class_count += 1
                    _add_symbol(node.name)
                    documentable_count += 1
                    cls_doc = ast.get_docstring(node)
                    if cls_doc:
                        documented_count += 1
                        _add_docstring(cls_doc)
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    function_count += 1
                    if isinstance(node, ast.AsyncFunctionDef):
                        async_function_count += 1
                    _add_symbol(node.name)

                    documentable_count += 1
                    fn_doc = ast.get_docstring(node)
                    if fn_doc:
                        documented_count += 1
                        _add_docstring(fn_doc)

                    args = list(node.args.posonlyargs) + list(node.args.args) + list(
                        node.args.kwonlyargs
                    )
                    if node.args.vararg is not None:
                        args.append(node.args.vararg)
                    if node.args.kwarg is not None:
                        args.append(node.args.kwarg)

                    for arg in args:
                        if arg.arg in ("self", "cls"):
                            continue
                        annotatable_slots += 1
                        if arg.annotation is not None:
                            annotated_slots += 1

                    # Count return annotation slot for every function
                    annotatable_slots += 1
                    if node.returns is not None:
                        annotated_slots += 1
                elif isinstance(node, try_node_types):
                    try_except_count += 1

        if documentable_count > 0:
            docstring_coverage = round(documented_count / documentable_count, 3)
        elif python_files_analyzed > 0 and module_docstrings_present > 0:
            docstring_coverage = round(
                min(1.0, module_docstrings_present / python_files_analyzed), 3
            )
        else:
            docstring_coverage = 0.0

        type_annotation_coverage = (
            round(annotated_slots / annotatable_slots, 3)
            if annotatable_slots > 0
            else 0.0
        )

        return {
            "python_files_analyzed": python_files_analyzed,
            "python_files_skipped": python_files_skipped,
            "function_count": function_count,
            "async_function_count": async_function_count,
            "class_count": class_count,
            "docstring_coverage": docstring_coverage,
            "type_annotation_coverage": type_annotation_coverage,
            "try_except_count": try_except_count,
            "imported_libraries": sorted(imported_libs_set),
            "symbol_names": symbol_names,
            "docstrings": docstrings,
        }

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

    async def _fetch_authorship_signals(
        self,
        client: httpx.AsyncClient,
        headers: Dict[str, str],
        owner: str,
        repo: str,
        repo_info: Dict[str, Any],
        expected_username: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Inspect repository contributors and commit history to verify student
        authorship, team commit share, development span, and backdating patterns.
        Gracefully degrades when contributor/commit endpoints are unavailable or mocked.
        """
        expected_lower = expected_username.strip().lower() if expected_username else None
        repo_is_fork = bool(repo_info.get("fork", False))
        repo_created_dt = _parse_iso_dt(repo_info.get("created_at"))
        owner_matches_student = bool(expected_lower and owner.lower() == expected_lower)

        contributors_checked = False
        contributor_logins: List[str] = []
        contributions_by_login: Dict[str, int] = {}
        total_contributions = 0

        try:
            contrib_resp = await client.get(
                f"https://api.github.com/repos/{owner}/{repo}/contributors?per_page=30",
                headers=headers,
            )
            if contrib_resp.status_code == 200:
                raw_contribs = contrib_resp.json()
                if isinstance(raw_contribs, list):
                    contributors_checked = True
                    for entry in raw_contribs:
                        if not isinstance(entry, dict):
                            continue
                        login = str(entry.get("login") or "").strip().lower()
                        count = int(entry.get("contributions", 0) or 0)
                        if login:
                            contributor_logins.append(login)
                            contributions_by_login[login] = (
                                contributions_by_login.get(login, 0) + count
                            )
                        total_contributions += count
        except (httpx.HTTPError, StopAsyncIteration, ValueError):
            pass

        commits_checked = False
        distinct_days = set()
        commit_dates: List[datetime] = []
        suspected_backdated_commits = 0
        commit_author_counts: Dict[str, int] = {}

        try:
            commits_resp = await client.get(
                f"https://api.github.com/repos/{owner}/{repo}/commits?per_page=30",
                headers=headers,
            )
            if commits_resp.status_code == 200:
                raw_commits = commits_resp.json()
                if isinstance(raw_commits, list):
                    commits_checked = True
                    for item in raw_commits:
                        if not isinstance(item, dict):
                            continue
                        author_obj = item.get("author") or {}
                        commit_obj = item.get("commit") or {}
                        commit_author = commit_obj.get("author") or {}
                        commit_committer = commit_obj.get("committer") or {}

                        login = str(author_obj.get("login") or "").strip().lower()
                        if login:
                            commit_author_counts[login] = (
                                commit_author_counts.get(login, 0) + 1
                            )

                        author_dt = _parse_iso_dt(commit_author.get("date"))
                        committer_dt = _parse_iso_dt(commit_committer.get("date"))
                        effective_dt = committer_dt or author_dt
                        if effective_dt:
                            commit_dates.append(effective_dt)
                            distinct_days.add(effective_dt.date().isoformat())

                        if author_dt:
                            if repo_created_dt and (repo_created_dt - author_dt).days > 7:
                                suspected_backdated_commits += 1
                            elif (
                                committer_dt
                                and abs((committer_dt - author_dt).days) > 7
                            ):
                                suspected_backdated_commits += 1
        except (httpx.HTTPError, StopAsyncIteration, ValueError):
            pass

        student_commit_count = 0
        if expected_lower:
            if contributors_checked:
                student_commit_count = contributions_by_login.get(expected_lower, 0)
            if student_commit_count == 0 and commits_checked:
                student_commit_count = commit_author_counts.get(expected_lower, 0)

        if expected_lower and (contributors_checked or commits_checked):
            is_contributor = (
                owner_matches_student
                or expected_lower in contributor_logins
                or expected_lower in commit_author_counts
                or student_commit_count > 0
            )
        else:
            is_contributor = bool(owner_matches_student)

        denom = total_contributions if total_contributions > 0 else sum(
            commit_author_counts.values()
        )
        if denom > 0 and expected_lower:
            student_commit_share = round(min(1.0, student_commit_count / denom), 3)
        else:
            student_commit_share = 1.0 if owner_matches_student else 0.0

        commit_span_days = 0
        if len(commit_dates) >= 2:
            commit_span_days = max(0, (max(commit_dates) - min(commit_dates)).days)

        return {
            "authorship_checked": bool(contributors_checked or commits_checked),
            "expected_username": expected_username,
            "owner_matches_student": owner_matches_student,
            "repo_is_fork": repo_is_fork,
            "is_contributor": is_contributor,
            "student_commit_count": student_commit_count,
            "total_contributors": len(
                set(contributor_logins) | set(commit_author_counts.keys())
            ),
            "student_commit_share": student_commit_share,
            "distinct_commit_days": len(distinct_days),
            "commit_span_days": commit_span_days,
            "suspected_backdated_commits": suspected_backdated_commits,
        }

    async def crawl_repository(
        self,
        github_url: str,
        stage_callback: StageCallback = None,
        expected_username: Optional[str] = None,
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

                authorship = await self._fetch_authorship_signals(
                    client=client,
                    headers=headers,
                    owner=owner,
                    repo=repo,
                    repo_info=repo_info,
                    expected_username=expected_username,
                )
                ast_signals = self.extract_ast_signals(samples)

                return {
                    "owner": owner,
                    "repo": repo,
                    "branch": default_branch,
                    "file_count": len(filtered_paths),
                    "signals": signals,
                    "sampled_files": list(samples.keys()),
                    "samples": samples,
                    "authorship": authorship,
                    "ast_signals": ast_signals,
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
