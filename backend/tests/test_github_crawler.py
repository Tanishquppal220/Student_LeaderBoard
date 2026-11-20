import pytest

from app.services.evaluators.github_crawler import GitHubCrawler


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


@pytest.mark.asyncio
async def test_crawl_repository_fallback():
    crawler = GitHubCrawler()
    res = await crawler.crawl_repository("https://github.com/mock-user/mock-repo")
    assert "signals" in res
    assert "file_count" in res
    assert res["file_count"] > 0
    assert "samples" in res
