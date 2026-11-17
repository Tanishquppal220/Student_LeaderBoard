import uuid
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserRegister(BaseModel):
    """Schema for student self-registration."""

    email: EmailStr
    password: str = Field(
        min_length=8, description="Password must be at least 8 characters"
    )
    name: str = Field(min_length=1, max_length=150)
    roll_number: str = Field(min_length=1, max_length=50)
    branch: str = Field(min_length=1, max_length=50)
    year: int = Field(ge=1, le=6, description="Academic year (1 to 6)")
    cgpa: Optional[float] = Field(
        default=0.0, ge=0.0, le=10.0, description="Current CGPA (0.0 to 10.0)"
    )
    github_username: Optional[str] = Field(default=None, max_length=100)


class UserLogin(BaseModel):
    """Schema for user credentials login."""

    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """Schema for JWT token pair response."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    """Schema for requesting new access token with refresh token."""

    refresh_token: str


class StudentProfileBrief(BaseModel):
    """Brief profile information returned with User details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    roll_number: str
    branch: str
    year: int
    cgpa: float
    github_username: Optional[str] = None
    composite_score: float
    is_verified: bool


class UserResponse(BaseModel):
    """Schema for user account representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: str
    is_active: bool
    student_profile: Optional[StudentProfileBrief] = None
