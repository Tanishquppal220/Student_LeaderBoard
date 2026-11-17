import uuid
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class BaseAchievementSchema(BaseModel):
    """Base config for all achievement schemas."""

    model_config = ConfigDict(from_attributes=True)


# --- Certifications ---
class CertificationCreate(BaseAchievementSchema):
    title: str = Field(min_length=1, max_length=200)
    issuer: str = Field(min_length=1, max_length=150)
    issue_date: Optional[date] = None
    expiry_date: Optional[date] = None
    credential_url: Optional[str] = Field(default=None, max_length=500)
    score: Optional[float] = Field(default=None, ge=0.0)


class CertificationResponse(CertificationCreate):
    id: uuid.UUID
    student_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --- MOOC Courses ---
class MoocCourseCreate(BaseAchievementSchema):
    platform: str = Field(min_length=1, max_length=100)
    course_name: str = Field(min_length=1, max_length=200)
    duration_hours: int = Field(
        ge=1, le=10000, description="Duration in hours (at least 1)"
    )
    completion_date: Optional[date] = None
    certificate_url: Optional[str] = Field(default=None, max_length=500)


class MoocCourseResponse(MoocCourseCreate):
    id: uuid.UUID
    student_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --- Hackathons ---
class HackathonCreate(BaseAchievementSchema):
    name: str = Field(min_length=1, max_length=200)
    organizer: str = Field(min_length=1, max_length=150)
    year: int = Field(ge=2015, le=2100)
    position: str = Field(
        default="participant",
        max_length=50,
        description="e.g. 1st, 2nd, 3rd, finalist, participant",
    )
    prize_amount: Optional[float] = Field(default=None, ge=0.0)


class HackathonResponse(HackathonCreate):
    id: uuid.UUID
    student_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --- Projects ---
class ProjectCreate(BaseAchievementSchema):
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    tech_stack: List[str] = Field(default_factory=list, description="Technologies used")
    github_url: Optional[str] = Field(default=None, max_length=500)
    live_url: Optional[str] = Field(default=None, max_length=500)


class ProjectResponse(ProjectCreate):
    id: uuid.UUID
    student_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --- Publications ---
class PublicationCreate(BaseAchievementSchema):
    title: str = Field(min_length=1, max_length=300)
    journal_or_conference: str = Field(min_length=1, max_length=250)
    year: int = Field(ge=2015, le=2100)
    doi_url: Optional[str] = Field(default=None, max_length=500)
    impact_factor: Optional[float] = Field(default=None, ge=0.0)


class PublicationResponse(PublicationCreate):
    id: uuid.UUID
    student_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --- Internships ---
class InternshipCreate(BaseAchievementSchema):
    company: str = Field(min_length=1, max_length=150)
    role: str = Field(min_length=1, max_length=100)
    duration_months: int = Field(
        ge=1, le=36, description="Duration in months (1 to 36)"
    )
    stipend_monthly: Optional[float] = Field(default=None, ge=0.0)


class InternshipResponse(InternshipCreate):
    id: uuid.UUID
    student_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --- Workshops ---
class WorkshopCreate(BaseAchievementSchema):
    name: str = Field(min_length=1, max_length=200)
    role: str = Field(default="attendee", max_length=50)  # attendee, speaker, organizer
    date: Optional[date] = None


class WorkshopResponse(WorkshopCreate):
    id: uuid.UUID
    student_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


# --- Leadership Roles ---
class LeadershipRoleCreate(BaseAchievementSchema):
    club_or_org: str = Field(min_length=1, max_length=150)
    role: str = Field(min_length=1, max_length=100)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    description: Optional[str] = None


class LeadershipRoleResponse(LeadershipRoleCreate):
    id: uuid.UUID
    student_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
