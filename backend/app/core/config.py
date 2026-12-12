from pathlib import Path
from typing import Any, List

from pydantic import Field, field_validator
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

    # Persistent Logging
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = "logs"
    LOG_FILE: str = "app.log"
    LOG_MAX_BYTES: int = 10 * 1024 * 1024  # 10MB
    LOG_BACKUP_COUNT: int = 5

    # CORS
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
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

    # Initial Admin Account (seeded via init_db on startup)
    INITIAL_ADMIN_EMAIL: str = Field(
        default="",
        description="Email address for the environment-configured initial admin user",
    )
    INITIAL_ADMIN_PASSWORD: str = Field(
        default="",
        description="Password for the environment-configured initial admin user",
    )

    # GitHub Readme Stats & OAuth
    GITHUB_STATS_URL: str = "http://localhost:9000"
    GITHUB_CLIENT_ID: str = Field(default="", description="GitHub OAuth App Client ID")
    GITHUB_CLIENT_SECRET: str = Field(
        default="", description="GitHub OAuth App Client Secret"
    )
    GITHUB_REDIRECT_URI: str = Field(
        default="http://localhost:5173/auth/callback/github",
        description="GitHub OAuth Callback Redirect URI",
    )

    # Model-Agnostic AI Evaluation Engine
    LLM_PROVIDER: str = Field(
        default="bedrock",
        description="Active AI provider: 'bedrock', 'ollama', 'openai_compatible', 'mock'",
    )
    LLM_REPO_MODEL: str = Field(
        default="us.anthropic.claude-haiku-4-5-20251001-v1:0",
        description="Model for code analysis & project complexity (e.g. Claude Haiku, Qwen 2.5 7B, Gemma 4)",
    )
    LLM_DOC_MODEL: str = Field(
        default="us.anthropic.claude-sonnet-4-20250514-v1:0",
        description="Model for multimodal document & certificate OCR (e.g. Claude Sonnet 4, Qwen2-VL)",
    )
    LLM_BASE_URL: str = Field(
        default="http://localhost:11434/v1",
        description="Base URL for Ollama / vLLM / OpenAI-compatible endpoint",
    )
    LLM_API_KEY: str = Field(
        default="ollama",
        description="API key for OpenAI-compatible endpoint (dummy key for local Ollama)",
    )
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS: int = 2000

    # Local NLP & OCR Pipeline Settings
    NLP_BACKEND: str = Field(
        default="local",
        description="Active NLP backend: 'local' (CPU ONNX/classical NLP) or 'mock' (hermetic tests)",
    )
    OCR_ENGINE: str = Field(
        default="rapidocr",
        description="Local OCR engine identifier (e.g. 'rapidocr')",
    )
    ENABLE_LOCAL_OCR: bool = Field(
        default=True,
        description="Whether to run local PDF text extraction and OCR preprocessing",
    )
    NLP_MIN_OCR_CHARS: int = Field(
        default=40,
        description="Minimum native PDF text length before falling back to page rasterization + OCR",
    )
    NLP_WEIGHTS_DIR: Path = Field(
        default=BACKEND_DIR / "app" / "services" / "nlp" / "weights",
        description="Directory containing local ONNX NLP/forensics weights and vocabularies",
    )
    ENABLE_ONNX_NLP: bool = Field(
        default=True,
        description="Whether to run local CPU ONNX inference when weights are available",
    )

    # AWS Bedrock Specific Settings (used when LLM_PROVIDER="bedrock")
    AWS_ACCESS_KEY_ID: str = Field(default="", description="AWS Access Key ID")
    AWS_SECRET_ACCESS_KEY: str = Field(default="", description="AWS Secret Access Key")
    AWS_REGION: str = Field(default="us-east-1", description="AWS Bedrock Region")
    BEDROCK_REPO_MODEL_ID: str = Field(
        default="us.anthropic.claude-haiku-4-5-20251001-v1:0",
        description="Legacy alias for Bedrock repo model ID",
    )
    BEDROCK_DOC_MODEL_ID: str = Field(
        default="us.anthropic.claude-sonnet-4-20250514-v1:0",
        description="Legacy alias for Bedrock doc model ID",
    )

    # Document Upload & Storage Settings
    UPLOAD_DIR: Path = REPO_ROOT / "backend" / "uploads"
    MAX_UPLOAD_SIZE_BYTES: int = 10 * 1024 * 1024  # 10MB
    ALLOWED_UPLOAD_MIME_TYPES: List[str] = [
        "application/pdf",
        "image/png",
        "image/jpeg",
        "image/jpg",
    ]

    # Queue & Worker Settings
    EVALUATION_STREAM_KEY: str = "stream:evaluations"
    EVALUATION_CONSUMER_GROUP: str = "evaluators_group"
    WORKER_CONCURRENCY: int = 3
    AI_AUTO_APPROVE_THRESHOLD: float = 0.85

    # Directory Paths
    BASE_DIR: Path = root
    ROOT_PATH: Path = root

    @field_validator("ENVIRONMENT", mode="before")
    @classmethod
    def normalize_environment(cls, value: Any) -> str:
        """Normalize and validate ENVIRONMENT to 'development' or 'production'."""
        if value is None:
            return "development"
        normalized = str(value).strip().lower()
        aliases = {
            "dev": "development",
            "development": "development",
            "prod": "production",
            "production": "production",
        }
        if normalized not in aliases:
            raise ValueError(
                f"Invalid ENVIRONMENT '{value}'. Allowed values: 'development', 'production'."
            )
        return aliases[normalized]

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def normalize_log_level(cls, value: Any) -> str:
        """Normalize and validate LOG_LEVEL."""
        if value is None:
            return "INFO"
        normalized = str(value).strip().upper()
        valid_levels = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG", "NOTSET"}
        if normalized not in valid_levels:
            raise ValueError(
                f"Invalid LOG_LEVEL '{value}'. Allowed values: {sorted(valid_levels)}."
            )
        return normalized

    @field_validator("INITIAL_ADMIN_EMAIL", mode="before")
    @classmethod
    def normalize_initial_admin_email(cls, value: Any) -> str:
        """Normalize INITIAL_ADMIN_EMAIL to trimmed lowercase (empty string when unset)."""
        if value is None:
            return ""
        return str(value).strip().lower()

    @property
    def is_production(self) -> bool:
        """Return True when running in production environment."""
        return self.ENVIRONMENT == "production"

    @property
    def is_development(self) -> bool:
        """Return True when running in development environment."""
        return self.ENVIRONMENT == "development"

    @property
    def resolved_log_dir(self) -> Path:
        """Resolve LOG_DIR to an absolute path, anchoring relative paths to BACKEND_DIR."""
        log_path = Path(self.LOG_DIR)
        if log_path.is_absolute():
            return log_path
        return BACKEND_DIR / log_path

    def validate_production_settings(self) -> None:
        """Fail fast on insecure defaults or mock backends when running in production."""
        if not self.is_production:
            return
        default_secret = "change_this_to_a_super_secure_random_secret_key_at_least_32_chars"
        if not self.SECRET_KEY or self.SECRET_KEY == default_secret or len(self.SECRET_KEY) < 32:
            raise RuntimeError(
                "Insecure SECRET_KEY in production: configure a unique secret at least 32 characters long."
            )
        if (self.LLM_PROVIDER or "").strip().lower() == "mock":
            raise RuntimeError("LLM_PROVIDER='mock' is not allowed in production.")
        if (self.NLP_BACKEND or "").strip().lower() == "mock":
            raise RuntimeError("NLP_BACKEND='mock' is not allowed in production.")
        if "*" in self.ALLOWED_ORIGINS:
            raise RuntimeError("Wildcard '*' in ALLOWED_ORIGINS is not allowed in production.")


# Global singleton settings instance
settings = Settings()
