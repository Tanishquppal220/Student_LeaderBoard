from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
    verify_password,
)
from app.models.user import StudentProfile, User, UserRole
from app.schemas.auth import (
    RefreshTokenRequest,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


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
    # Check if email is already taken
    email_check = await db.execute(select(User).where(User.email == payload.email))
    if email_check.scalar_one_or_none() is not None:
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
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A student with this registration number already exists",
        )

    # Create User account
    user = User(
        email=payload.email,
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

    return created_user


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
    stmt = select(User).where(User.email == payload.email)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated",
        )

    token_data = {"sub": str(user.id), "role": user.role.value}
    access_token = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data=token_data)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
    )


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
    stmt = select(User).where(User.email == form_data.username)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None or not verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is deactivated",
        )

    token_data = {"sub": str(user.id), "role": user.role.value}
    access_token = create_access_token(data=token_data)
    refresh_token = create_refresh_token(data=token_data)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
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
            raise credentials_exception
        user_id_str: str = token_payload.get("sub", "")
        if not user_id_str:
            raise credentials_exception
    except (JWTError, ValueError):
        raise credentials_exception

    stmt = select(User).where(User.id == user_id_str)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise credentials_exception

    token_data = {"sub": str(user.id), "role": user.role.value}
    new_access_token = create_access_token(data=token_data)
    new_refresh_token = create_refresh_token(data=token_data)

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
