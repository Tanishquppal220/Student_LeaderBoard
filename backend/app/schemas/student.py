import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, NonNegativeFloat, field_validator

from app.schemas.achievements import (
    CertificationResponse,
    HackathonResponse,
    InternshipResponse,
    LeadershipRoleResponse,
    MoocCourseResponse,
    ProjectResponse,
    PublicationResponse,
    WorkshopResponse,
)
from app.schemas.connected_account import ConnectedAccountResponse


class StudentProfileUpdate(BaseModel):
    """Schema for student updating their own profile details with normalization."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    program: Optional[str] = Field(default=None, min_length=1, max_length=50)
    branch: Optional[str] = Field(default=None, min_length=1, max_length=50)
    batch: Optional[int] = Field(default=None, ge=2000, le=2100)
    year: Optional[int] = Field(default=None, ge=1, le=6)
    cgpa: Optional[float] = Field(
        default=None, ge=0.0, le=10.0, description="CGPA (0.00 to 10.00)"
    )
    github_username: Optional[str] = Field(
        default=None,
        pattern=r"^[a-zA-Z0-9]([a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?$",
        description="Valid GitHub username format",
    )

    @field_validator("name", "program", "branch", mode="before")
    @classmethod
    def strip_and_validate_nonempty(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        stripped = v.strip()
        if not stripped:
            raise ValueError("Field cannot be whitespace only")
        return stripped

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


class StudentProfileDetailResponse(BaseModel):
    """Full student profile representation including all achievements and ranking metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    registration_number: str
    program: str
    branch: str
    batch: int
    cgpa: float
    github_username: Optional[str] = None
    github_score: NonNegativeFloat = 0.0
    leetcode_username: Optional[str] = None
    leetcode_score: NonNegativeFloat = 0.0
    composite_score: NonNegativeFloat = 0.0
    is_verified: bool
    created_at: datetime
    updated_at: datetime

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

    # Nested achievement lists
    certifications: List[CertificationResponse] = Field(default_factory=list)
    mooc_courses: List[MoocCourseResponse] = Field(default_factory=list)
    hackathons: List[HackathonResponse] = Field(default_factory=list)
    projects: List[ProjectResponse] = Field(default_factory=list)
    publications: List[PublicationResponse] = Field(default_factory=list)
    internships: List[InternshipResponse] = Field(default_factory=list)
    workshops: List[WorkshopResponse] = Field(default_factory=list)
    leadership_roles: List[LeadershipRoleResponse] = Field(default_factory=list)
    connected_accounts: List[ConnectedAccountResponse] = Field(default_factory=list)
