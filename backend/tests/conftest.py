from typing import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.database import engine
from app.core.redis import close_redis
from app.main import app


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
