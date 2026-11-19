from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app import root

# Determine project directories using pathlib
BACKEND_DIR: Path = root.parent
REPO_ROOT: Path = BACKEND_DIR.parent

# Check for .env file location (prefer repo root, fallback to backend dir)
_env_file = REPO_ROOT / ".env"
if not _env_file.exists():
    _env_file = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_env_file if _env_file.exists() else None,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application Information
    PROJECT_NAME: str = "Student Leaderboard API"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # CORS
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "*",
    ]

    # Database (PostgreSQL 16 with asyncpg)
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/student_leaderboard",
        description="Async SQLAlchemy database connection string",
    )
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30

    # Cache & PubSub (Redis 7)
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL for caching and delta pub/sub",
    )

    # Security & JWT Tokens
    SECRET_KEY: str = Field(
        default="change_this_to_a_super_secure_random_secret_key_at_least_32_chars",
        description="Secret key for JWT generation and verification",
    )
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # GitHub Readme Stats & OAuth
    GITHUB_STATS_URL: str = "http://localhost:9000"
    GITHUB_CLIENT_ID: str = Field(default="", description="GitHub OAuth App Client ID")
    GITHUB_CLIENT_SECRET: str = Field(default="", description="GitHub OAuth App Client Secret")
    GITHUB_REDIRECT_URI: str = Field(
        default="http://localhost:5173/auth/callback/github",
        description="GitHub OAuth Callback Redirect URI",
    )

    # Directory Paths
    BASE_DIR: Path = root
    ROOT_PATH: Path = root


# Global singleton settings instance
settings = Settings()
