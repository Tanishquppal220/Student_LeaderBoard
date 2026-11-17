import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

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


class StudentProfileUpdate(BaseModel):
    """Schema for student updating their own profile details."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    branch: Optional[str] = Field(default=None, min_length=1, max_length=50)
    year: Optional[int] = Field(default=None, ge=1, le=6)
    cgpa: Optional[float] = Field(
        default=None, ge=0.0, le=10.0, description="CGPA (0.0 to 10.0)"
    )
    github_username: Optional[str] = Field(
        default=None,
        pattern=r"^[a-zA-Z0-9]([a-zA-Z0-9-]{0,37}[a-zA-Z0-9])?$",
        description="Valid GitHub username format",
    )


class StudentProfileDetailResponse(BaseModel):
    """Full student profile representation including all achievements and ranking metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    roll_number: str
    branch: str
    year: int
    cgpa: float
    github_username: Optional[str] = None
    github_score: float
    composite_score: float
    is_verified: bool
    created_at: datetime
    updated_at: datetime

    # Nested achievement lists
    certifications: List[CertificationResponse] = Field(default_factory=list)
    mooc_courses: List[MoocCourseResponse] = Field(default_factory=list)
    hackathons: List[HackathonResponse] = Field(default_factory=list)
    projects: List[ProjectResponse] = Field(default_factory=list)
    publications: List[PublicationResponse] = Field(default_factory=list)
    internships: List[InternshipResponse] = Field(default_factory=list)
    workshops: List[WorkshopResponse] = Field(default_factory=list)
    leadership_roles: List[LeadershipRoleResponse] = Field(default_factory=list)
