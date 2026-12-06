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
