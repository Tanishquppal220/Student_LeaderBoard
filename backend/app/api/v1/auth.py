import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.init_db import DEMO_ADMIN_EMAIL, DEMO_STUDENT_EMAIL
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
    verify_password,
)
from app.models.user import StudentProfile, User, UserRole
from app.schemas.auth import (
    AuthConfigResponse,
    RefreshTokenRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])


def _ensure_demo_login_allowed(email: str) -> None:
    """Block login attempts for hardcoded demo accounts in production."""
    if not settings.is_production:
        return
    normalized_email = email.strip().lower()
    if normalized_email in {
        DEMO_ADMIN_EMAIL.lower(),
        DEMO_STUDENT_EMAIL.lower(),
    }:
        logger.warning(
            "Blocked demo account login attempt in production for email=%s",
            normalized_email,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Demo accounts are disabled in production. "
                "Please register or sign in with a real account."
            ),
        )


@router.get(
    "/config",
    response_model=AuthConfigResponse,
    summary="Get public authentication environment configuration",
)
async def get_auth_config():
    """Return environment flags controlling demo account availability."""
    return AuthConfigResponse(
        environment=settings.ENVIRONMENT,
        is_production=settings.is_production,
        demo_accounts_enabled=not settings.is_production,
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Student self-registration",
)
async def register_student(
    payload: UserRegister,
    db: AsyncSession = Depends(get_db),
):
    """Register a new student account and create their profile."""
    normalized_email = payload.email.strip().lower()
    # Check if email is already taken (case-insensitive)
    email_check = await db.execute(
        select(User).where(func.lower(User.email) == normalized_email)
    )
    if email_check.scalar_one_or_none() is not None:
        logger.warning("Registration rejected: duplicate email=%s", normalized_email)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email address already exists",
        )

    # Check if registration number is already registered
    reg_check = await db.execute(
        select(StudentProfile).where(
            StudentProfile.registration_number == payload.registration_number
        )
    )
    if reg_check.scalar_one_or_none() is not None:
        logger.warning(
            "Registration rejected: duplicate registration_number=%s",
            payload.registration_number,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this registration number already exists",
        )

    # Create User account
    user = User(
        email=normalized_email,
        password_hash=get_password_hash(payload.password),
        role=UserRole.STUDENT,
        is_active=True,
    )
    db.add(user)
    await db.flush()  # Populates user.id for foreign key

    # Create StudentProfile
    profile = StudentProfile(
        user_id=user.id,
        name=payload.name,
        registration_number=payload.registration_number,
        program=payload.program,
        branch=payload.branch,
        batch=payload.batch,
        cgpa=payload.cgpa or 0.0,
        github_username=payload.github_username,
        github_score=0.0,
        composite_score=0.0,
        is_verified=False,  # Defaults to unverified per policy
    )
    db.add(profile)
    await db.commit()

    # Re-fetch user with student_profile relationship loaded
    stmt = (
        select(User)
        .options(selectinload(User.student_profile))
        .where(User.id == user.id)
    )
    result = await db.execute(stmt)
    created_user = result.scalar_one()

    logger.info(
        "Student registered: user_id=%s email=%s registration_number=%s",
        created_user.id,
        created_user.email,
        payload.registration_number,
    )
    return created_user


async def _authenticate_and_issue_tokens(
    email: str, password: str, db: AsyncSession
) -> TokenResponse:
    """Validate demo policy, verify credentials, and issue JWT token pair."""
    _ensure_demo_login_allowed(email)

    normalized_email = email.strip().lower()
    stmt = select(User).where(func.lower(User.email) == normalized_email)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None or not verify_password(password, user.password_hash):
        logger.warning("Login failed: invalid credentials for email=%s", email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        logger.warning(
            "Login blocked: deactivated account user_id=%s email=%s",
            user.id,
            user.email,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated",
        )

    token_data = {"sub": str(user.id), "role": user.role.value}
    access_token = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data=token_data)

    logger.info(
        "User logged in: user_id=%s email=%s role=%s",
        user.id,
        user.email,
        user.role.value,
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate and obtain JWT token pair",
)
async def login_user(
    payload: UserLogin,
    db: AsyncSession = Depends(get_db),
):
    """Verify credentials and return access + refresh tokens."""
    return await _authenticate_and_issue_tokens(payload.email, payload.password, db)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="OAuth2 password form login for Swagger UI",
)
async def login_oauth2_form(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Authenticate via OAuth2 form-data (username/password) for Swagger UI /docs."""
    return await _authenticate_and_issue_tokens(
        form_data.username, form_data.password, db
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate refresh token and issue new access token",
)
async def refresh_access_token(
    payload: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db),
):
    """Validate refresh token and issue a fresh access token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        token_payload = decode_token(payload.refresh_token)
        if token_payload.get("type") != "refresh":
            logger.warning("Token refresh failed: non-refresh token provided")
            raise credentials_exception
        user_id_str: str = token_payload.get("sub", "")
        if not user_id_str:
            logger.warning("Token refresh failed: missing subject claim")
            raise credentials_exception
        user_id = uuid.UUID(user_id_str)
    except (JWTError, ValueError):
        logger.warning("Token refresh failed: invalid or expired token")
        raise credentials_exception

    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        logger.warning(
            "Token refresh failed: user missing or inactive for user_id=%s",
            user_id_str,
        )
        raise credentials_exception

    token_data = {"sub": str(user.id), "role": user.role.value}
    new_access_token = create_access_token(data=token_data)
    new_refresh_token = create_refresh_token(data=token_data)

    logger.info("Access token refreshed: user_id=%s", user.id)
    return TokenResponse(
        access_token=new_access_token,
        refresh_token=new_refresh_token,
        token_type="bearer",
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user profile",
)
async def get_my_profile(current_user: User = Depends(get_current_user)):
    """Retrieve the currently authenticated user's profile and verification status."""
    return current_user
