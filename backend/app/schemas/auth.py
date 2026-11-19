import uuid
from typing import Any, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    NonNegativeFloat,
    field_validator,
    model_validator,
)


class UserRegister(BaseModel):
    """Schema for student self-registration with input normalization."""

    email: EmailStr
    password: str = Field(
        min_length=8, description="Password must be at least 8 characters"
    )
    name: str = Field(min_length=1, max_length=150)
    registration_number: str = Field(
        min_length=1,
        max_length=50,
        pattern=r"^\d+$",
        description="Numeric college registration number (digits only)",
    )
    program: str = Field(
        default="BTech",
        min_length=1,
        max_length=50,
        description="Academic degree program (e.g. BTech, MTech, BCA)",
    )
    branch: str = Field(
        min_length=1,
        max_length=50,
        description="Department / specialization branch (e.g. CSE, ECE)",
    )
    batch: int = Field(
        default=2028,
        ge=2000,
        le=2100,
        description="Graduation passing year batch (e.g. 2028)",
    )
    cgpa: Optional[float] = Field(
        default=0.0, ge=0.0, le=10.0, description="Current CGPA (0.00 to 10.00)"
    )
    github_username: Optional[str] = Field(
        default=None,
        max_length=100,
        pattern=r"^[a-zA-Z0-9]([a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?$",
    )

    @model_validator(mode="before")
    @classmethod
    def handle_legacy_fields(cls, values: Any) -> Any:
        if isinstance(values, dict):
            # Support roll_number -> registration_number transition
            if "roll_number" in values and "registration_number" not in values:
                val = str(values["roll_number"]).strip()
                digits = "".join(ch for ch in val if ch.isdigit())
                values["registration_number"] = digits if digits else "20260001"
            # Support year -> batch transition
            if "year" in values and "batch" not in values:
                try:
                    y = int(values["year"])
                    values["batch"] = 2028 - max(0, min(3, y - 1))
                except (ValueError, TypeError):
                    values["batch"] = 2028
        return values

    @field_validator("name", "program", "branch", mode="before")
    @classmethod
    def strip_text(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        if not v:
            raise ValueError("Field cannot be empty or whitespace only")
        return v

    @field_validator("registration_number", mode="before")
    @classmethod
    def validate_numeric_registration(cls, v: Any) -> str:
        if v is None:
            raise ValueError("Registration Number is required")
        val_str = str(v).strip()
        if not val_str:
            raise ValueError("Registration Number cannot be empty or whitespace only")
        if not val_str.isdigit():
            raise ValueError("Registration Number must contain numeric digits only (0-9)")
        return val_str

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
    registration_number: str
    program: str
    branch: str
    batch: int
    cgpa: float
    github_username: Optional[str] = None
    leetcode_username: Optional[str] = None
    composite_score: NonNegativeFloat = 0.0
    is_verified: bool

    @property
    def roll_number(self) -> str:
        return self.registration_number

    @property
    def year(self) -> int:
        from datetime import datetime, timezone

        curr_year = datetime.now(timezone.utc).year
        diff = self.batch - curr_year
        if diff <= 0:
            return 4
        elif diff == 1:
            return 3
        elif diff == 2:
            return 2
        else:
            return 1


class UserResponse(BaseModel):
    """Schema for user account representation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    role: str
    is_active: bool
    student_profile: Optional[StudentProfileBrief] = None
