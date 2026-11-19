import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_admin, require_student
from app.api.v1.api import api_router
from app.core.config import settings
from app.core.database import get_db
from app.core.init_db import init_db
from app.core.redis import close_redis
from app.models.user import StudentProfile, User

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager for startup and shutdown routines."""
    try:
        await init_db()
        logger.info("Application startup: Demo database accounts ready.")
    except Exception as exc:
        logger.warning("Could not auto-initialize demo database accounts: %s", exc)
    yield
    await close_redis()


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Real-time multi-parameter student ranking and leaderboard API",
    version=settings.VERSION,
    debug=settings.DEBUG,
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

# Mount API Routers
app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["Health"])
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
        "roll_number": profile.registration_number,
    }


@app.get("/api/v1/auth/admin-only", tags=["Auth"])
async def admin_only_route(admin: User = Depends(require_admin)):
    """Protected endpoint accessible only by admin accounts."""
    return {
        "admin_id": str(admin.id),
        "email": admin.email,
        "role": admin.role,
    }
