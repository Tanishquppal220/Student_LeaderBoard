import asyncio
import os
import tempfile
from pathlib import Path
from typing import AsyncGenerator

# ISOLATE TEST DATABASE, REDIS CACHE, ENVIRONMENT, AND LOGGING
# Direct all test operations away from development/production database,
# Redis DB 0, and production mode to prevent test artifacts from polluting real data.
os.environ["ENVIRONMENT"] = "development"
os.environ["INITIAL_ADMIN_EMAIL"] = ""
os.environ["INITIAL_ADMIN_PASSWORD"] = ""
os.environ.setdefault(
    "LOG_DIR",
    str(Path(tempfile.gettempdir()) / "student_leaderboard_test_logs"),
)
os.environ.setdefault("LOG_FILE", "test_app.log")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/student_leaderboard_test",
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/1")
os.environ.setdefault("LLM_PROVIDER", "mock")
os.environ.setdefault("NLP_BACKEND", "mock")

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.database import engine
from app.core.redis import close_redis
from app.main import app


def pytest_configure(config):
    """Seed baseline admin and scoring weights on the test database once at startup."""
    from app.core.database import engine
    from app.core.init_db import init_db
    from app.core.redis import close_redis

    async def _setup():
        await init_db()
        await engine.dispose()
        await close_redis()

    try:
        asyncio.run(_setup())
    except Exception:
        pass


@pytest_asyncio.fixture(autouse=True)
async def cleanup_database_connections():
    """Ensure engine connection pool and redis clients are disposed cleanly between test loops."""
    yield
    await engine.dispose()
    await close_redis()


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Async HTTP test client bound directly to the FastAPI app via ASGITransport."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
