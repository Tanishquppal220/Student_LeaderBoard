from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.services.evaluators.github_crawler import GitHubCrawler, GitHubCrawlError


def test_parse_repo_url():
    crawler = GitHubCrawler()
    assert crawler.parse_repo_url("https://github.com/tiangolo/fastapi") == (
        "tiangolo",
        "fastapi",
    )
    assert crawler.parse_repo_url("https://github.com/tiangolo/fastapi.git") == (
        "tiangolo",
        "fastapi",
    )
    assert crawler.parse_repo_url("https://github.com/tiangolo/fastapi/") == (
        "tiangolo",
        "fastapi",
    )
    assert crawler.parse_repo_url("git@github.com:tiangolo/fastapi.git") == (
        "tiangolo",
        "fastapi",
    )
    assert crawler.parse_repo_url("https://gitlab.com/user/repo") is None
    assert crawler.parse_repo_url("") is None


def test_is_pruned():
    crawler = GitHubCrawler()
    assert crawler.is_pruned("node_modules/react/index.js") is True
    assert crawler.is_pruned(".git/objects/abc") is True
    assert crawler.is_pruned("venv/bin/activate") is True
    assert crawler.is_pruned("package-lock.json") is True
    assert crawler.is_pruned("assets/hero.png") is True
    assert crawler.is_pruned("dist/bundle.min.js") is True

    assert crawler.is_pruned("backend/app/main.py") is False
    assert crawler.is_pruned("Dockerfile") is False
    assert crawler.is_pruned("tests/test_scoring.py") is False
    assert crawler.is_pruned("prisma/schema.prisma") is False


def test_detect_architectural_signals():
    crawler = GitHubCrawler()
    paths = [
        "Dockerfile",
        "docker-compose.yml",
        "backend/tests/test_api.py",
        "alembic/versions/001_init.py",
        ".github/workflows/ci.yml",
        "README.md",
        ".env.example",
    ]
    signals = crawler.detect_architectural_signals(paths)
    assert signals["has_docker"] is True
    assert signals["has_tests"] is True
    assert signals["has_database"] is True
    assert signals["has_ci_cd"] is True
    assert signals["has_documentation"] is True
    assert signals["has_environment"] is True


def test_select_top_sample_files():
    crawler = GitHubCrawler()
    paths = [
        "pyproject.toml",
        "app/models.py",
        "app/main.py",
        "app/services/scoring.py",
        "tests/test_app.py",
        "docs/index.md",
        "scripts/run.sh",
    ]
    selected = crawler.select_top_sample_files(paths)
    assert len(selected) <= 5
    assert "pyproject.toml" in selected
    assert "app/models.py" in selected
    assert "app/main.py" in selected
    assert "tests/test_app.py" in selected


def _make_response(status_code: int, json_data=None, text: str = "", headers=None):
    resp = MagicMock(spec=httpx.Response)
    resp.status_code = status_code
    resp.headers = headers or {}
    resp.text = text
    if json_data is not None:
        resp.json.return_value = json_data
    return resp


@pytest.mark.asyncio
async def test_crawl_repository_success():
    crawler = GitHubCrawler(max_attempts=2, base_delay=0.0, max_jitter=0.0)
    responses = [
        _make_response(200, json_data={"default_branch": "main", "stargazers_count": 12}),
        _make_response(
            200,
            json_data={
                "tree": [
                    {"type": "blob", "path": "README.md"},
                    {"type": "blob", "path": "pyproject.toml"},
                    {"type": "blob", "path": "app/main.py"},
                    {"type": "blob", "path": "tests/test_app.py"},
                    {"type": "blob", "path": "Dockerfile"},
                ]
            },
        ),
        _make_response(200, text="# Demo Repo\nFullstack FastAPI demo project."),
        _make_response(200, text="[project]\nname='demo'"),
        _make_response(200, text="from fastapi import FastAPI\napp = FastAPI()"),
        _make_response(200, text="def test_ok(): assert True"),
    ]

    with patch("httpx.AsyncClient.get", side_effect=responses):
        res = await crawler.crawl_repository("https://github.com/student/demo-repo")

    assert res["owner"] == "student"
    assert res["repo"] == "demo-repo"
    assert res["branch"] == "main"
    assert res["file_count"] == 5
    assert res["signals"]["has_docker"] is True
    assert res["signals"]["has_tests"] is True
    assert res["sampled_files"][0] == "README.md"
    assert "app/main.py" in res["samples"]


@pytest.mark.asyncio
async def test_crawl_repository_retries_with_jitter_on_transient_error():
    crawler = GitHubCrawler(max_attempts=3, base_delay=0.2, max_jitter=0.1)
    responses = [
        _make_response(503, text="Service Unavailable"),
        _make_response(
            429, text="rate limit", headers={"X-RateLimit-Remaining": "0"}
        ),
        _make_response(200, json_data={"default_branch": "main"}),
        _make_response(
            200,
            json_data={
                "tree": [
                    {"type": "blob", "path": "README.md"},
                    {"type": "blob", "path": "app/main.py"},
                ]
            },
        ),
        _make_response(200, text="# Retry Repo\nExplains the retry repo."),
        _make_response(200, text="print('hello')"),
    ]

    sleep_delays = []

    async def fake_sleep(delay: float):
        sleep_delays.append(delay)

    with (
        patch("httpx.AsyncClient.get", side_effect=responses),
        patch(
            "app.services.evaluators.github_crawler.asyncio.sleep",
            side_effect=fake_sleep,
        ),
        patch(
            "app.services.evaluators.github_crawler.random.uniform",
            return_value=0.05,
        ),
    ):
        res = await crawler.crawl_repository("https://github.com/student/retry-repo")

    assert res["file_count"] == 2
    assert res["sampled_files"][0] == "README.md"
    assert len(sleep_delays) == 2
    assert sleep_delays[0] == pytest.approx(0.25)
    assert sleep_delays[1] == pytest.approx(0.45)


@pytest.mark.asyncio
async def test_crawl_repository_raises_on_missing_readme():
    crawler = GitHubCrawler(max_attempts=2, base_delay=0.0, max_jitter=0.0)
    responses = [
        _make_response(200, json_data={"default_branch": "main"}),
        _make_response(
            200,
            json_data={"tree": [{"type": "blob", "path": "app/main.py"}]},
        ),
    ]

    with patch("httpx.AsyncClient.get", side_effect=responses):
        with pytest.raises(GitHubCrawlError) as exc_info:
            await crawler.crawl_repository("https://github.com/student/no-readme-repo")

    assert exc_info.value.error_type == "missing_readme"


@pytest.mark.asyncio
async def test_crawl_repository_raises_on_404_no_synthetic_fallback():
    crawler = GitHubCrawler(max_attempts=3, base_delay=0.01, max_jitter=0.01)
    with patch(
        "httpx.AsyncClient.get",
        new=AsyncMock(return_value=_make_response(404, text="Not Found")),
    ):
        with pytest.raises(GitHubCrawlError) as exc_info:
            await crawler.crawl_repository("https://github.com/mock-user/missing-repo")

    assert exc_info.value.error_type == "not_found"
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_crawl_repository_raises_on_invalid_url():
    crawler = GitHubCrawler()
    with pytest.raises(GitHubCrawlError) as exc_info:
        await crawler.crawl_repository("https://gitlab.com/user/repo")

    assert exc_info.value.error_type == "invalid_url"


@pytest.mark.asyncio
async def test_crawl_repository_extracts_authorship_and_backdated_commits():
    crawler = GitHubCrawler(max_attempts=1, base_delay=0.0, max_jitter=0.0)
    responses = [
        _make_response(
            200,
            json_data={
                "default_branch": "main",
                "fork": False,
                "created_at": "2026-10-01T00:00:00Z",
            },
        ),
        _make_response(
            200,
            json_data={
                "tree": [
                    {"type": "blob", "path": "README.md"},
                    {"type": "blob", "path": "app/main.py"},
                ]
            },
        ),
        _make_response(200, text="# Student Project\nReal architecture notes."),
        _make_response(200, text="from fastapi import FastAPI\napp = FastAPI()"),
        _make_response(
            200,
            json_data=[
                {"login": "actual-author", "contributions": 18},
                {"login": "teammate", "contributions": 2},
            ],
        ),
        _make_response(
            200,
            json_data=[
                {
                    "author": {"login": "actual-author"},
                    "commit": {
                        "author": {"date": "2026-06-01T10:00:00Z"},
                        "committer": {"date": "2026-10-02T10:00:00Z"},
                    },
                },
                {
                    "author": {"login": "actual-author"},
                    "commit": {
                        "author": {"date": "2026-10-03T10:00:00Z"},
                        "committer": {"date": "2026-10-03T10:00:00Z"},
                    },
                },
                {
                    "author": {"login": "actual-author"},
                    "commit": {
                        "author": {"date": "2026-05-01T10:00:00Z"},
                        "committer": {"date": "2026-10-04T10:00:00Z"},
                    },
                },
            ],
        ),
    ]

    with patch("httpx.AsyncClient.get", side_effect=responses):
        res = await crawler.crawl_repository(
            "https://github.com/actual-author/project-x",
            expected_username="actual-author",
        )

    auth = res["authorship"]
    assert auth["authorship_checked"] is True
    assert auth["owner_matches_student"] is True
    assert auth["is_contributor"] is True
    assert auth["student_commit_count"] == 18
    assert auth["total_contributors"] == 2
    assert auth["student_commit_share"] == 0.9
    assert auth["distinct_commit_days"] == 3
    assert auth["commit_span_days"] == 2
    assert auth["suspected_backdated_commits"] == 2


def test_extract_ast_signals_parses_python_structure():
    sampled_files = {
        "README.md": "# Demo",
        "package.json": '{"name": "demo"}',
        "app/service.py": (
            '"""Service module."""\n'
            "import os\n"
            "from fastapi import APIRouter\n"
            "from .helpers import util\n"
            "\n"
            "class ScoringService:\n"
            '    """Computes normalized scores."""\n'
            "\n"
            "    async def compute(self, score: float, weight: float) -> float:\n"
            '        """Compute weighted score."""\n'
            "        try:\n"
            "            return score * weight\n"
            "        except ZeroDivisionError:\n"
            "            return 0.0\n"
            "\n"
            "def helper(x):\n"
            "    return x\n"
        ),
    }

    signals = GitHubCrawler.extract_ast_signals(sampled_files)

    assert signals["python_files_analyzed"] == 1
    assert signals["python_files_skipped"] == 0
    assert signals["class_count"] == 1
    assert signals["function_count"] == 2
    assert signals["async_function_count"] == 1
    assert signals["try_except_count"] == 1
    # 2 of 3 defs/classes (ScoringService + compute) have docstrings; helper does not
    assert signals["docstring_coverage"] == pytest.approx(0.667, abs=0.001)
    # compute(score, weight)->float has 3/3 annotated; helper(x)->None has 0/2; total 3/5 = 0.6
    assert signals["type_annotation_coverage"] == pytest.approx(0.6, abs=0.001)
    assert signals["imported_libraries"] == ["fastapi", "os"]
    assert "ScoringService" in signals["symbol_names"]
    assert "compute" in signals["symbol_names"]
    assert "helper" in signals["symbol_names"]
    assert any("Computes normalized scores." in d for d in signals["docstrings"])


def test_extract_ast_signals_skips_syntax_errors_gracefully():
    sampled_files = {
        "broken.py": "def broken(:\n    pass\n",
        "valid.py": (
            "import json\n"
            "def load_items(raw: str) -> list:\n"
            '    """Load JSON items."""\n'
            "    try:\n"
            "        return json.loads(raw)\n"
            "    except ValueError:\n"
            "        return []\n"
        ),
        "truncated.py": "def clean_fn() -> int:\n    return 1\n\n... [truncated]",
    }

    signals = GitHubCrawler.extract_ast_signals(sampled_files)

    assert signals["python_files_analyzed"] == 2
    assert signals["python_files_skipped"] == 1
    assert signals["function_count"] == 2
    assert signals["try_except_count"] == 1
    assert signals["imported_libraries"] == ["json"]
    assert "load_items" in signals["symbol_names"]
    assert "clean_fn" in signals["symbol_names"]


def test_extract_ast_signals_empty_input():
    signals = GitHubCrawler.extract_ast_signals({})
    assert signals["python_files_analyzed"] == 0
    assert signals["python_files_skipped"] == 0
    assert signals["function_count"] == 0
    assert signals["async_function_count"] == 0
    assert signals["class_count"] == 0
    assert signals["docstring_coverage"] == 0.0
    assert signals["type_annotation_coverage"] == 0.0
    assert signals["try_except_count"] == 0
    assert signals["imported_libraries"] == []
    assert signals["symbol_names"] == []


@pytest.mark.asyncio
async def test_crawl_repository_includes_ast_signals():
    crawler = GitHubCrawler(max_attempts=1, base_delay=0.0, max_jitter=0.0)
    responses = [
        _make_response(200, json_data={"default_branch": "main"}),
        _make_response(
            200,
            json_data={
                "tree": [
                    {"type": "blob", "path": "README.md"},
                    {"type": "blob", "path": "app/main.py"},
                ]
            },
        ),
        _make_response(200, text="# Demo Repo\nFastAPI backend."),
        _make_response(
            200,
            text=(
                "from fastapi import FastAPI\n"
                "async def health() -> dict:\n"
                '    """Health check."""\n'
                "    return {'ok': True}\n"
            ),
        ),
    ]

    with patch("httpx.AsyncClient.get", side_effect=responses):
        res = await crawler.crawl_repository("https://github.com/student/ast-demo")

    assert "ast_signals" in res
    assert res["ast_signals"]["python_files_analyzed"] == 1
    assert res["ast_signals"]["async_function_count"] == 1
    assert res["ast_signals"]["imported_libraries"] == ["fastapi"]
