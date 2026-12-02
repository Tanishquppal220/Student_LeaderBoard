import logging
import uuid
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest
from fastapi.routing import APIRoute
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import delete, select

from app.core.config import BACKEND_DIR, Settings, settings
from app.core.database import AsyncSessionLocal
from app.core.init_db import (
    DEMO_ADMIN_EMAIL,
    DEMO_ADMIN_PASSWORD,
    DEMO_STUDENT_EMAIL,
    DEMO_STUDENT_PASSWORD,
    init_db,
)
from app.core.logging_config import setup_logging
from app.core.security import get_password_hash
from app.main import app
from app.models.scoring import ScoringWeight
from app.models.user import User, UserRole


def test_environment_normalization_and_properties():
    """Verify ENVIRONMENT normalization, validation, and helper properties."""
    dev_settings = Settings(ENVIRONMENT="  DeVeLoPmEnT ")
    assert dev_settings.ENVIRONMENT == "development"
    assert dev_settings.is_development is True
    assert dev_settings.is_production is False

    prod_settings = Settings(ENVIRONMENT="PRODUCTION")
    assert prod_settings.ENVIRONMENT == "production"
    assert prod_settings.is_production is True
    assert prod_settings.is_development is False

    prod_alias = Settings(ENVIRONMENT="prod")
    assert prod_alias.ENVIRONMENT == "production"
    assert prod_alias.is_production is True

    with pytest.raises(ValidationError):
        Settings(ENVIRONMENT="staging")


def test_resolved_log_dir_and_database_echo_guard():
    """Verify relative LOG_DIR anchors to BACKEND_DIR and production disables SQL echo."""
    rel_settings = Settings(LOG_DIR="logs/prod", ENVIRONMENT="production", DEBUG=True)
    assert rel_settings.resolved_log_dir == BACKEND_DIR / "logs" / "prod"
    echo_in_prod = (
        False
        if rel_settings.is_production
        else bool(rel_settings.DEBUG and rel_settings.is_development)
    )
    assert echo_in_prod is False

    abs_path = Path("/tmp/custom_leaderboard_logs")
    abs_settings = Settings(LOG_DIR=str(abs_path), ENVIRONMENT="development", DEBUG=True)
    assert abs_settings.resolved_log_dir == abs_path
    echo_in_dev = (
        False
        if abs_settings.is_production
        else bool(abs_settings.DEBUG and abs_settings.is_development)
    )
    assert echo_in_dev is True


@pytest.mark.asyncio
async def test_auth_config_and_health_endpoints_dev_vs_prod(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    """Verify /api/v1/auth/config and health endpoints reflect current environment."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    dev_res = await client.get("/api/v1/auth/config")
    assert dev_res.status_code == 200
    assert dev_res.json() == {
        "environment": "development",
        "is_production": False,
        "demo_accounts_enabled": True,
    }

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    prod_res = await client.get("/api/v1/auth/config")
    assert prod_res.status_code == 200
    assert prod_res.json() == {
        "environment": "production",
        "is_production": True,
        "demo_accounts_enabled": False,
    }

    health_res = await client.get("/api/v1/health")
    assert health_res.status_code == 200
    assert health_res.json()["environment"] == "production"


@pytest.mark.asyncio
async def test_init_db_skips_demo_accounts_in_production_and_seeds_weights(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """Ensure init_db skips demo accounts/achievements in production but seeds ScoringWeight."""
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(User).where(
                User.email.in_([DEMO_ADMIN_EMAIL, DEMO_STUDENT_EMAIL])
            )
        )
        await session.execute(delete(ScoringWeight))
        await session.commit()

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    with caplog.at_level(logging.INFO, logger="app.core.init_db"):
        await init_db()

    assert "skipping demo admin, demo student" in caplog.text.lower()

    async with AsyncSessionLocal() as session:
        demo_users = (
            await session.execute(
                select(User).where(
                    User.email.in_([DEMO_ADMIN_EMAIL, DEMO_STUDENT_EMAIL])
                )
            )
        ).scalars().all()
        assert demo_users == []

        active_weights = (
            await session.execute(
                select(ScoringWeight).where(ScoringWeight.is_active.is_(True))
            )
        ).scalars().all()
        assert len(active_weights) >= 1

        # Verify inactive demo admin is NOT reactivated in production
        inactive_admin = User(
            email=DEMO_ADMIN_EMAIL,
            password_hash=get_password_hash(DEMO_ADMIN_PASSWORD),
            role=UserRole.ADMIN,
            is_active=False,
        )
        session.add(inactive_admin)
        await session.commit()

    await init_db()

    async with AsyncSessionLocal() as session:
        refetched_admin = (
            await session.execute(
                select(User).where(User.email == DEMO_ADMIN_EMAIL)
            )
        ).scalar_one()
        assert refetched_admin.is_active is False

    # Restore dev demo seed for clean test DB state
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    await init_db()


@pytest.mark.asyncio
async def test_login_blocks_demo_accounts_in_production_but_allows_real_users(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """Demo logins must return 403 in production while newly registered users can log in."""
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")

    with caplog.at_level(logging.WARNING, logger="app.api.v1.auth"):
        admin_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "Admin@University.EDU",
                "password": DEMO_ADMIN_PASSWORD,
            },
        )
        assert admin_res.status_code == 403
        assert "demo accounts are disabled in production" in admin_res.json()["detail"].lower()

        student_res = await client.post(
            "/api/v1/auth/login",
            json={
                "email": DEMO_STUDENT_EMAIL,
                "password": DEMO_STUDENT_PASSWORD,
            },
        )
        assert student_res.status_code == 403

        token_res = await client.post(
            "/api/v1/auth/token",
            data={
                "username": DEMO_STUDENT_EMAIL,
                "password": DEMO_STUDENT_PASSWORD,
            },
        )
        assert token_res.status_code == 403

    assert "blocked demo account login attempt in production" in caplog.text.lower()

    # Newly registered real student succeeds in production
    suffix = uuid.uuid4().hex[:6]
    real_email = f"real.prod.{suffix}@univ.edu"
    real_password = "RealProdPassword123!"
    reg_number = f"2027{int(uuid.uuid4().int % 1000000):06d}"

    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": real_email,
            "password": real_password,
            "name": "Real Production Student",
            "registration_number": reg_number,
            "program": "BTech",
            "branch": "CSE",
            "batch": 2027,
        },
    )
    assert reg_res.status_code == 201

    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": real_email, "password": real_password},
    )
    assert login_res.status_code == 200
    assert "access_token" in login_res.json()


@pytest.mark.asyncio
async def test_setup_logging_persistent_file_http_middleware_and_redaction(
    client: AsyncClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Verify idempotent setup_logging(), persistent log output, middleware logs, and secret redaction."""
    log_dir = tmp_path / "persistent_logs"
    log_file = "app_test.log"

    monkeypatch.setattr(settings, "LOG_DIR", str(log_dir))
    monkeypatch.setattr(settings, "LOG_FILE", log_file)
    monkeypatch.setattr(settings, "LOG_LEVEL", "INFO")

    try:
        path1 = setup_logging()
        path2 = setup_logging()
        assert path1 == path2
        assert path1.exists()

        root_handlers = [
            h
            for h in logging.getLogger().handlers
            if getattr(h, "_student_leaderboard_managed_handler", False)
        ]
        assert len(root_handlers) == 2
        assert any(isinstance(h, RotatingFileHandler) for h in root_handlers)

        # Emit logs across root, uvicorn, uvicorn.access, uvicorn.error, fastapi, app.*
        logging.getLogger().info("root-log-check")
        logging.getLogger("uvicorn").info("uvicorn-log-check")
        logging.getLogger("uvicorn.access").info("uvicorn-access-check")
        logging.getLogger("uvicorn.error").info("uvicorn-error-check")
        logging.getLogger("fastapi").info("fastapi-log-check")
        logging.getLogger("app.custom").info("app-custom-log-check")

        try:
            raise RuntimeError("synthetic-traceback-error")
        except RuntimeError:
            logging.getLogger("app.custom").exception("captured-exception-check")

        # Exercise HTTP middleware and auth logging (ensure password & JWT are NOT logged)
        suffix = uuid.uuid4().hex[:6]
        email = f"logcheck.{suffix}@univ.edu"
        secret_password = f"UltraSecretPwd_{suffix}!"
        reg_number = f"2028{int(uuid.uuid4().int % 1000000):06d}"

        reg_res = await client.post(
            "/api/v1/auth/register",
            json={
                "email": email,
                "password": secret_password,
                "name": "Log Check Student",
                "registration_number": reg_number,
                "program": "BTech",
                "branch": "CSE",
                "batch": 2028,
            },
        )
        assert reg_res.status_code == 201

        login_res = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": secret_password},
        )
        assert login_res.status_code == 200
        tokens = login_res.json()

        refresh_res = await client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": tokens["refresh_token"]},
        )
        assert refresh_res.status_code == 200

        # Also check unhandled exception middleware logging on a temporary route
        async def _boom():
            raise ValueError("middleware-boom-error")

        boom_route = APIRoute("/_test_unhandled_error", _boom, methods=["GET"], include_in_schema=False)
        app.router.routes.insert(0, boom_route)
        try:
            transport = ASGITransport(app=app, raise_app_exceptions=False)
            async with AsyncClient(transport=transport, base_url="http://testserver") as err_client:
                err_res = await err_client.get("/_test_unhandled_error")
                assert err_res.status_code == 500
        finally:
            app.router.routes[:] = [
                r for r in app.router.routes if getattr(r, "path", None) != "/_test_unhandled_error"
            ]

        for handler in logging.getLogger().handlers:
            handler.flush()

        log_contents = path1.read_text(encoding="utf-8")

        for marker in (
            "root-log-check",
            "uvicorn-log-check",
            "uvicorn-access-check",
            "uvicorn-error-check",
            "fastapi-log-check",
            "app-custom-log-check",
            "RuntimeError: synthetic-traceback-error",
            "HTTP POST /api/v1/auth/register -> status_code=201",
            "HTTP POST /api/v1/auth/login -> status_code=200",
            "HTTP POST /api/v1/auth/refresh -> status_code=200",
            "duration_ms=",
            "client_ip=",
            "Student registered:",
            "User logged in:",
            "Access token refreshed:",
            "Unhandled exception during HTTP request method=GET path=/_test_unhandled_error",
            "ValueError: middleware-boom-error",
        ):
            assert marker in log_contents, f"Missing expected log marker: {marker}"

        # Ensure sensitive secrets never appear in logs
        assert secret_password not in log_contents
        assert tokens["access_token"] not in log_contents
        assert tokens["refresh_token"] not in log_contents
    finally:
        monkeypatch.undo()
        setup_logging(force=True)


@pytest.mark.asyncio
async def test_initial_admin_from_env_in_production_and_guardrails(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """Verify env-configured admin seeding, login, password sync, and guardrails in production."""
    suffix = uuid.uuid4().hex[:8]
    admin_email = f"Admin.Prod.{suffix}@University.EDU"
    normalized_email = admin_email.lower()
    initial_password = f"ProdAdminPass_{suffix}!"
    rotated_password = f"ProdAdminPassRotated_{suffix}!"
    student_email = f"existing.student.{suffix}@university.edu"

    try:
        # 1. Seed initial admin in production while skipping demo accounts
        monkeypatch.setattr(settings, "ENVIRONMENT", "production")
        monkeypatch.setattr(settings, "INITIAL_ADMIN_EMAIL", admin_email)
        monkeypatch.setattr(settings, "INITIAL_ADMIN_PASSWORD", initial_password)

        await init_db()

        async with AsyncSessionLocal() as session:
            created_admin = (
                await session.execute(
                    select(User).where(User.email == normalized_email)
                )
            ).scalar_one_or_none()
            assert created_admin is not None
            assert created_admin.role == UserRole.ADMIN
            assert created_admin.is_active is True

        # 2. Log in with mixed-case email and verify admin API access
        login_res = await client.post(
            "/api/v1/auth/login",
            json={"email": admin_email, "password": initial_password},
        )
        assert login_res.status_code == 200
        access_token = login_res.json()["access_token"]

        admin_students_res = await client.get(
            "/api/v1/admin/students",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert admin_students_res.status_code == 200

        # 3. Idempotent re-seed + password update when INITIAL_ADMIN_PASSWORD changes
        monkeypatch.setattr(settings, "INITIAL_ADMIN_PASSWORD", rotated_password)
        await init_db()

        old_login_res = await client.post(
            "/api/v1/auth/login",
            json={"email": normalized_email, "password": initial_password},
        )
        assert old_login_res.status_code == 401

        new_login_res = await client.post(
            "/api/v1/auth/login",
            json={"email": normalized_email, "password": rotated_password},
        )
        assert new_login_res.status_code == 200

        # 4. Guardrail: refuse demo admin email in production
        monkeypatch.setattr(settings, "INITIAL_ADMIN_EMAIL", DEMO_ADMIN_EMAIL)
        monkeypatch.setattr(settings, "INITIAL_ADMIN_PASSWORD", initial_password)
        with caplog.at_level(logging.ERROR, logger="app.core.init_db"):
            await init_db()
        assert "refusing to seed demo email" in caplog.text.lower()

        # 5. Guardrail: warn when only one of email/password is set
        caplog.clear()
        monkeypatch.setattr(settings, "INITIAL_ADMIN_EMAIL", f"only_email.{suffix}@univ.edu")
        monkeypatch.setattr(settings, "INITIAL_ADMIN_PASSWORD", "")
        with caplog.at_level(logging.WARNING, logger="app.core.init_db"):
            await init_db()
        assert "both initial_admin_email and initial_admin_password must be set" in caplog.text.lower()

        # 6. Guardrail: refuse to escalate an existing student account
        async with AsyncSessionLocal() as session:
            session.add(
                User(
                    email=student_email,
                    password_hash=get_password_hash("StudentPass123!"),
                    role=UserRole.STUDENT,
                    is_active=True,
                )
            )
            await session.commit()

        caplog.clear()
        monkeypatch.setattr(settings, "INITIAL_ADMIN_EMAIL", student_email)
        monkeypatch.setattr(settings, "INITIAL_ADMIN_PASSWORD", initial_password)
        with caplog.at_level(logging.WARNING, logger="app.core.init_db"):
            await init_db()
        assert "existing non-admin account already uses this email" in caplog.text.lower()

        async with AsyncSessionLocal() as session:
            unchanged_student = (
                await session.execute(select(User).where(User.email == student_email))
            ).scalar_one()
            assert unchanged_student.role == UserRole.STUDENT
    finally:
        monkeypatch.undo()
        async with AsyncSessionLocal() as session:
            await session.execute(
                delete(User).where(User.email.in_([normalized_email, student_email]))
            )
            await session.commit()
