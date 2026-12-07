import uuid
from datetime import date, datetime
from datetime import date as py_date
from typing import Any, Dict, List, Literal, Optional

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    NonNegativeFloat,
    PositiveInt,
    field_validator,
    model_validator,
)


class BaseAchievementSchema(BaseModel):
    """Base configuration and reusable validators for all achievement schemas."""

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def sanitize_string(cls, v: Optional[str]) -> Optional[str]:
        """Strip leading/trailing whitespace and ensure non-empty."""
        if v is None:
            return None
        stripped = v.strip()
        return stripped if stripped else None

    @classmethod
    def empty_str_to_none(cls, v: Optional[str]) -> Optional[str]:
        """Convert empty string to None for optional URL fields."""
        if isinstance(v, str) and not v.strip():
            return None
        return v


# --- Certifications ---
class CertificationCreate(BaseAchievementSchema):
    title: str = Field(min_length=1, max_length=200)
    issuer: str = Field(min_length=1, max_length=150)
    issue_date: Optional[date] = None
    expiry_date: Optional[date] = None
    credential_url: Optional[HttpUrl] = None
    score: Optional[NonNegativeFloat] = None
    document_path: Optional[str] = None
    document_hash: Optional[str] = None
    document_mime_type: Optional[str] = None

    @field_validator("title", "issuer", mode="before")
    @classmethod
    def clean_text(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        if not v:
            raise ValueError("Field cannot be empty or whitespace only")
        return v

    @field_validator("credential_url", mode="before")
    @classmethod
    def clean_url(cls, v):
        return cls.empty_str_to_none(v)

    @model_validator(mode="after")
    def validate_dates(self) -> "CertificationCreate":
        if self.issue_date and self.expiry_date and self.expiry_date < self.issue_date:
            raise ValueError("Expiry date cannot be earlier than issue date")
        return self


class CertificationResponse(BaseAchievementSchema):
    id: uuid.UUID
    student_id: uuid.UUID
    title: str
    issuer: str
    issue_date: Optional[date] = None
    expiry_date: Optional[date] = None
    credential_url: Optional[str] = None
    score: Optional[float] = None
    verification_status: str = "PENDING"
    score_awarded: Optional[float] = None
    confidence_score: Optional[float] = None
    ai_evaluation: Optional[Dict[str, Any]] = None
    verified_at: Optional[datetime] = None
    verified_by: Optional[str] = None
    document_path: Optional[str] = None
    document_hash: Optional[str] = None
    document_mime_type: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- MOOC Courses ---
class MoocCourseCreate(BaseAchievementSchema):
    platform: str = Field(min_length=1, max_length=100)
    course_name: str = Field(min_length=1, max_length=200)
    duration_hours: PositiveInt = Field(
        default=40, le=10000, description="Duration in hours (at least 1)"
    )
    completion_date: Optional[date] = None
    certificate_url: Optional[HttpUrl] = None

    @field_validator("platform", "course_name", mode="before")
    @classmethod
    def clean_text(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        if not v:
            raise ValueError("Field cannot be empty or whitespace only")
        return v

    @field_validator("certificate_url", mode="before")
    @classmethod
    def clean_url(cls, v):
        return cls.empty_str_to_none(v)


class MoocCourseResponse(BaseAchievementSchema):
    id: uuid.UUID
    student_id: uuid.UUID
    platform: str
    course_name: str
    duration_hours: int
    completion_date: Optional[date] = None
    certificate_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Hackathons ---
class HackathonCreate(BaseAchievementSchema):
    name: str = Field(
        min_length=1,
        max_length=200,
        validation_alias=AliasChoices("name", "event_name", "project_title"),
    )
    organizer: str = Field(
        default="Independent",
        min_length=1,
        max_length=150,
        validation_alias=AliasChoices("organizer", "event_name"),
    )
    year: int = Field(
        default_factory=lambda: py_date.today().year,
        ge=2015,
        le=2100,
    )
    position: str = Field(
        default="participant",
        max_length=50,
        description="e.g. 1st, 2nd, 3rd, finalist, participant",
    )
    prize_amount: Optional[NonNegativeFloat] = None
    document_path: Optional[str] = None
    document_hash: Optional[str] = None
    document_mime_type: Optional[str] = None

    @field_validator("name", "organizer", "position", mode="before")
    @classmethod
    def clean_text(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        if not v:
            raise ValueError("Field cannot be empty or whitespace only")
        return v


class HackathonResponse(BaseAchievementSchema):
    id: uuid.UUID
    student_id: uuid.UUID
    name: str
    organizer: str
    year: int
    position: str
    prize_amount: Optional[float] = None
    verification_status: str = "PENDING"
    score_awarded: Optional[float] = None
    confidence_score: Optional[float] = None
    ai_evaluation: Optional[Dict[str, Any]] = None
    verified_at: Optional[datetime] = None
    verified_by: Optional[str] = None
    document_path: Optional[str] = None
    document_hash: Optional[str] = None
    document_mime_type: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Projects ---
class ProjectCreate(BaseAchievementSchema):
    title: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = None
    tech_stack: List[str] = Field(default_factory=list, description="Technologies used")
    github_url: Optional[HttpUrl] = Field(
        default=None,
        validation_alias=AliasChoices("github_url", "repo_url"),
    )
    live_url: Optional[HttpUrl] = Field(
        default=None,
        validation_alias=AliasChoices("live_url", "demo_url"),
    )

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, str):
            v = v.strip()
            return v if v else None
        return str(v).strip() or None

    @field_validator("description", mode="before")
    @classmethod
    def clean_desc(cls, v: Optional[str]) -> Optional[str]:
        return cls.sanitize_string(v)

    @field_validator("tech_stack", mode="before")
    @classmethod
    def clean_tech_stack(cls, v: Any) -> List[str]:
        if isinstance(v, str):
            return [t.strip() for t in v.split(",") if t.strip()]
        if isinstance(v, (list, tuple)):
            return [str(t).strip() for t in v if str(t).strip()]
        if v is None:
            return []
        return v

    @field_validator("github_url", "live_url", mode="before")
    @classmethod
    def clean_urls(cls, v):
        return cls.empty_str_to_none(v)

    @model_validator(mode="after")
    def ensure_title_or_github_url(self) -> "ProjectCreate":
        if not self.title:
            if self.github_url:
                slug = str(self.github_url).rstrip("/").split("/")[-1]
                if slug.endswith(".git"):
                    slug = slug[:-4]
                self.title = slug[:200] or "GitHub Project"
            else:
                raise ValueError("Either title or github_url is required")
        return self


class ProjectResponse(BaseAchievementSchema):
    id: uuid.UUID
    student_id: uuid.UUID
    title: str
    description: Optional[str] = None
    tech_stack: List[str]
    github_url: Optional[str] = None
    live_url: Optional[str] = None
    verification_status: str = "PENDING"
    score_awarded: Optional[float] = None
    confidence_score: Optional[float] = None
    ai_evaluation: Optional[Dict[str, Any]] = None
    verified_at: Optional[datetime] = None
    verified_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Publications ---
class PublicationCreate(BaseAchievementSchema):
    title: str = Field(min_length=1, max_length=300)
    journal_or_conference: str = Field(min_length=1, max_length=250)
    year: int = Field(
        default_factory=lambda: py_date.today().year,
        ge=2015,
        le=2100,
    )
    doi_url: Optional[HttpUrl] = Field(
        default=None,
        validation_alias=AliasChoices("doi_url", "doi_or_url"),
    )
    impact_factor: Optional[NonNegativeFloat] = None

    @field_validator("title", "journal_or_conference", mode="before")
    @classmethod
    def clean_text(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        if not v:
            raise ValueError("Field cannot be empty or whitespace only")
        return v

    @field_validator("doi_url", mode="before")
    @classmethod
    def clean_url(cls, v):
        return cls.empty_str_to_none(v)


class PublicationResponse(BaseAchievementSchema):
    id: uuid.UUID
    student_id: uuid.UUID
    title: str
    journal_or_conference: str
    year: int
    doi_url: Optional[str] = None
    impact_factor: Optional[float] = None
    verification_status: str = "PENDING"
    score_awarded: Optional[float] = None
    confidence_score: Optional[float] = None
    ai_evaluation: Optional[Dict[str, Any]] = None
    verified_at: Optional[datetime] = None
    verified_by: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Internships ---
InternshipEntryType = Literal["internship", "job_offer"]
InternshipProofStage = Literal[
    "offer_letter",
    "joining_proof",
    "completion_certificate",
    "experience_letter",
    "payslip",
]


class InternshipCreate(BaseAchievementSchema):
    company: str = Field(
        min_length=1,
        max_length=150,
        validation_alias=AliasChoices("company", "company_name"),
    )
    role: str = Field(min_length=1, max_length=100)
    entry_type: InternshipEntryType = "internship"
    proof_stage: InternshipProofStage = "offer_letter"
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    duration_months: PositiveInt = Field(
        default=3,
        le=36,
        description="Duration in months (1 to 36)",
    )
    stipend_monthly: Optional[NonNegativeFloat] = None
    ctc_annual: Optional[NonNegativeFloat] = None
    work_summary: Optional[str] = Field(default=None, max_length=4000)
    document_path: Optional[str] = None
    document_hash: Optional[str] = None
    document_mime_type: Optional[str] = None
    lor_document_path: Optional[str] = None
    lor_document_hash: Optional[str] = None
    lor_document_mime_type: Optional[str] = None

    @field_validator("company", "role", mode="before")
    @classmethod
    def clean_text(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        if not v:
            raise ValueError("Field cannot be empty or whitespace only")
        return v

    @field_validator("work_summary", mode="before")
    @classmethod
    def clean_work_summary(cls, v: Optional[str]) -> Optional[str]:
        return cls.sanitize_string(v)

    @model_validator(mode="after")
    def validate_dates(self) -> "InternshipCreate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("End date cannot be earlier than start date")
        return self


class InternshipProofUpdate(BaseAchievementSchema):
    proof_stage: Optional[InternshipProofStage] = None
    work_summary: Optional[str] = Field(default=None, max_length=4000)
    document_path: Optional[str] = None
    document_hash: Optional[str] = None
    document_mime_type: Optional[str] = None
    lor_document_path: Optional[str] = None
    lor_document_hash: Optional[str] = None
    lor_document_mime_type: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    stipend_monthly: Optional[NonNegativeFloat] = None
    ctc_annual: Optional[NonNegativeFloat] = None

    @field_validator("work_summary", mode="before")
    @classmethod
    def clean_work_summary(cls, v: Optional[str]) -> Optional[str]:
        return cls.sanitize_string(v)

    @field_validator(
        "document_path",
        "document_hash",
        "document_mime_type",
        "lor_document_path",
        "lor_document_hash",
        "lor_document_mime_type",
        mode="before",
    )
    @classmethod
    def clean_doc_fields(cls, v: Optional[str]) -> Optional[str]:
        return cls.sanitize_string(v)

    @model_validator(mode="after")
    def validate_dates(self) -> "InternshipProofUpdate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("End date cannot be earlier than start date")
        return self


class InternshipResponse(BaseAchievementSchema):
    id: uuid.UUID
    student_id: uuid.UUID
    company: str
    role: str
    entry_type: InternshipEntryType = "internship"
    proof_stage: InternshipProofStage = "offer_letter"
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    duration_months: int
    stipend_monthly: Optional[float] = None
    ctc_annual: Optional[float] = None
    work_summary: Optional[str] = None
    verification_status: str = "PENDING"
    score_awarded: Optional[float] = None
    confidence_score: Optional[float] = None
    ai_evaluation: Optional[Dict[str, Any]] = None
    verified_at: Optional[datetime] = None
    verified_by: Optional[str] = None
    document_path: Optional[str] = None
    document_hash: Optional[str] = None
    document_mime_type: Optional[str] = None
    lor_document_path: Optional[str] = None
    lor_document_hash: Optional[str] = None
    lor_document_mime_type: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Workshops ---
class WorkshopCreate(BaseAchievementSchema):
    name: str = Field(min_length=1, max_length=200)
    role: str = Field(default="attendee", max_length=50)
    date: Optional[py_date] = None

    @field_validator("name", "role", mode="before")
    @classmethod
    def clean_text(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        if not v:
            raise ValueError("Field cannot be empty or whitespace only")
        return v


class WorkshopResponse(BaseAchievementSchema):
    id: uuid.UUID
    student_id: uuid.UUID
    name: str
    role: str
    date: Optional[py_date] = None
    created_at: datetime
    updated_at: datetime


# --- Leadership Roles ---
class LeadershipRoleCreate(BaseAchievementSchema):
    club_or_org: str = Field(min_length=1, max_length=150)
    role: str = Field(min_length=1, max_length=100)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    description: Optional[str] = None

    @field_validator("club_or_org", "role", mode="before")
    @classmethod
    def clean_text(cls, v: str) -> str:
        if isinstance(v, str):
            v = v.strip()
        if not v:
            raise ValueError("Field cannot be empty or whitespace only")
        return v

    @field_validator("description", mode="before")
    @classmethod
    def clean_desc(cls, v: Optional[str]) -> Optional[str]:
        return cls.sanitize_string(v)

    @model_validator(mode="after")
    def validate_dates(self) -> "LeadershipRoleCreate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("End date cannot be earlier than start date")
        return self


class LeadershipRoleResponse(BaseAchievementSchema):
    id: uuid.UUID
    student_id: uuid.UUID
    club_or_org: str
    role: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Document Upload & Clarification Schemas ---
class DocumentUploadResponse(BaseModel):
    document_path: str
    document_hash: str
    mime_type: str
    file_name: str
    size_bytes: int
    tamper_risk_score: Optional[float] = None
    forensic_flags: List[str] = Field(default_factory=list)
    extracted_urls: List[str] = Field(default_factory=list)


class AchievementClarificationCreate(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    supporting_document_path: Optional[str] = None
    supporting_url: Optional[str] = None


class AchievementClarificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    achievement_type: str
    achievement_id: uuid.UUID
    student_id: uuid.UUID
    sender: str
    message: str
    supporting_document_path: Optional[str] = None
    supporting_url: Optional[str] = None
    created_at: datetime


class ScorecardBreakdown(BaseModel):
    tier: int
    tier_label: str
    score_awarded: float
    confidence: float
    fraud_flag: bool
    justification: str
    dimensions: Dict[str, float] = Field(default_factory=dict)
    actionable_tips: List[str] = Field(default_factory=list)


# --- Admin Triage Schemas ---
class TriageActionRequest(BaseModel):
    action: str = Field(
        ...,
        description="'APPROVE' | 'REQUEST_CLARIFICATION' | 'REJECT'",
    )
    notes: Optional[str] = None
    clarification_prompt: Optional[str] = None
    score_override: Optional[float] = None


class TriageItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    achievement_type: str
    student_id: uuid.UUID
    student_name: str
    registration_number: str
    title: str
    details: Dict[str, Any]
    verification_status: str
    score_awarded: Optional[float] = None
    confidence_score: Optional[float] = None
    ai_evaluation: Optional[Dict[str, Any]] = None
    document_path: Optional[str] = None
    clarifications: List[AchievementClarificationResponse] = Field(default_factory=list)
    created_at: datetime
