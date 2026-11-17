import uuid
from typing import Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    NonNegativeFloat,
    field_validator,
)


class UserRegister(BaseModel):
    """Schema for student self-registration with input normalization."""

    email: EmailStr
    password: str = Field(
        min_length=8, description="Password must be at least 8 characters"
    )
    name: str = Field(min_length=1, max_length=150)
    roll_number: str = Field(min_length=1, max_length=50)
    branch: str = Field(min_length=1, max_length=50)
    year: int = Field(ge=1, le=6, description="Academic year (1 to 6)")
    cgpa: Optional[float] = Field(
        default=0.0, ge=0.0, le=10.0, description="Current CGPA (0.00 to 10.00)"
    )
    github_username: Optional[str] = Field(
        default=None,
        max_length=100,
        pattern=r"^[a-zA-Z0-9]([a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?$",
    )

    @field_validator("name", "roll_number", "branch", mode="before")
    @classmethod
    def strip_text(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        if not v:
            raise ValueError("Field cannot be empty or whitespace only")
        return v

    @field_validator("github_username", mode="before")
    @classmethod
    def clean_github_username(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        stripped = v.strip()
        return stripped if stripped else None

    @field_validator("cgpa")
    @classmethod
    def round_cgpa(cls, v: Optional[float]) -> Optional[float]:
        if v is not None:
            return round(v, 2)
        return v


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
    composite_score: NonNegativeFloat = 0.0
    is_verified: bool


class UserResponse(BaseModel):
    """Schema for user account representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    role: str
    is_active: bool
    student_profile: Optional[StudentProfileBrief] = None
