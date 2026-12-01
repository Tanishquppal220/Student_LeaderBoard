import asyncio
import logging
import time
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin, require_student
from app.api.v1.api import api_router
from app.api.v1.websockets import (
    leaderboard_websocket_endpoint,
    redis_pubsub_listener,
    ws_manager,
)
from app.core.config import REPO_ROOT, settings
from app.core.database import get_db
from app.core.init_db import init_db
from app.core.logging_config import setup_logging
from app.core.redis import close_redis, init_evaluation_stream
from app.models.user import StudentProfile, User
from app.workers.evaluation_worker import start_evaluation_worker

setup_logging()
logger = logging.getLogger(__name__)
request_logger = logging.getLogger("app.http")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager for startup and shutdown routines."""
    setup_logging()
    listener_task = None
    worker_task = None
    worker_stop_event = asyncio.Event()

    try:
        await init_db()
        if settings.is_production:
            logger.info(
                "Application startup: Database initialized (environment=%s, demo accounts disabled).",
                settings.ENVIRONMENT,
            )
        else:
            logger.info(
                "Application startup: Demo database accounts ready (environment=%s).",
                settings.ENVIRONMENT,
            )
    except Exception as exc:
        logger.warning("Could not auto-initialize database: %s", exc)

    try:
        listener_task = asyncio.create_task(redis_pubsub_listener(ws_manager))
        logger.info("Application startup: Redis Pub/Sub WebSocket listener active.")
    except Exception as exc:
        logger.warning("Could not start Redis Pub/Sub WebSocket listener: %s", exc)

    try:
        await init_evaluation_stream()
        worker_task = asyncio.create_task(start_evaluation_worker(worker_stop_event))
        logger.info("Application startup: Redis Streams AI evaluation worker active.")
    except Exception as exc:
        logger.warning("Could not start Redis Streams AI evaluation worker: %s", exc)

    yield

    if worker_task:
        worker_stop_event.set()
        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass

    if listener_task:
        listener_task.cancel()
        try:
            await listener_task
        except asyncio.CancelledError:
            pass

    await close_redis()


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Real-time multi-parameter student ranking and leaderboard API",
    version=settings.VERSION,
    debug=False if settings.is_production else settings.DEBUG,
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Log every HTTP request with method, path, status code, latency, and client IP."""
    start_time = time.perf_counter()
    client_ip = request.client.host if request.client else "unknown"
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        client_ip = forwarded_for.split(",")[0].strip()

    method = request.method
    path = request.url.path

    try:
        response = await call_next(request)
    except Exception:
        duration_ms = (time.perf_counter() - start_time) * 1000.0
        request_logger.exception(
            "Unhandled exception during HTTP request method=%s path=%s client_ip=%s duration_ms=%.2f",
            method,
            path,
            client_ip,
            duration_ms,
        )
        raise

    duration_ms = (time.perf_counter() - start_time) * 1000.0
    if response.status_code >= 500:
        request_logger.error(
            "HTTP %s %s -> status_code=%d duration_ms=%.2f client_ip=%s",
            method,
            path,
            response.status_code,
            duration_ms,
            client_ip,
        )
    elif response.status_code >= 400:
        request_logger.warning(
            "HTTP %s %s -> status_code=%d duration_ms=%.2f client_ip=%s",
            method,
            path,
            response.status_code,
            duration_ms,
            client_ip,
        )
    else:
        request_logger.info(
            "HTTP %s %s -> status_code=%d duration_ms=%.2f client_ip=%s",
            method,
            path,
            response.status_code,
            duration_ms,
            client_ip,
        )

    return response


# Mount API Routers
app.include_router(api_router, prefix="/api/v1")

# Convenience root WebSocket endpoint
app.add_api_websocket_route("/ws/leaderboard", leaderboard_websocket_endpoint)


@app.get("/health", tags=["Health"])
@app.get("/api/v1/health", tags=["Health"])
async def health_check():
    """Basic health check endpoint returning service status."""
    return {
        "status": "ok",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/health/db", tags=["Health"])
async def db_health_check(db: AsyncSession = Depends(get_db)):
    """Database connectivity health check."""
    try:
        result = await db.execute(text("SELECT 1"))
        alive = result.scalar() == 1
        return {
            "status": "ok" if alive else "unhealthy",
            "database": "connected",
        }
    except Exception as exc:
        return {
            "status": "degraded",
            "database": f"error: {str(exc)}",
        }


# Security Verification Endpoints
@app.get("/api/v1/auth/verify-token", tags=["Auth"])
async def verify_user_token(current_user: User = Depends(get_current_user)):
    """Protected endpoint validating any active user token."""
    return {
        "user_id": str(current_user.id),
        "email": current_user.email,
        "role": current_user.role,
    }


@app.get("/api/v1/auth/student-only", tags=["Auth"])
async def student_only_route(profile: StudentProfile = Depends(require_student)):
    """Protected endpoint accessible only by student accounts."""
    return {
        "student_id": str(profile.id),
        "name": profile.name,
        "registration_number": profile.registration_number,
        "program": profile.program,
        "branch": profile.branch,
        "batch": profile.batch,
    }


@app.get("/api/v1/auth/admin-only", tags=["Auth"])
async def admin_only_route(admin: User = Depends(require_admin)):
    """Protected endpoint accessible only by admin accounts."""
    return {
        "admin_id": str(admin.id),
        "email": admin.email,
        "role": admin.role,
    }


# Mount Single-Port Frontend SPA (if built)
frontend_dist = REPO_ROOT / "frontend" / "dist"
if frontend_dist.is_dir() and (frontend_dist / "index.html").is_file():
    from starlette.responses import FileResponse
    from starlette.staticfiles import StaticFiles

    assets_dir = frontend_dist / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="spa-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa_frontend(full_path: str):
        """Serve static files or fallback to index.html for client-side React SPA routing."""
        target_file = frontend_dist / full_path
        if full_path and target_file.is_file():
            return FileResponse(target_file)
        return FileResponse(frontend_dist / "index.html")
