import uuid
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.achievements import (
    CertificationResponse,
    HackathonResponse,
    InternshipResponse,
    ProjectResponse,
    PublicationResponse,
)
from app.schemas.connected_account import ConnectedAccountResponse


class LeaderboardDimension(str, Enum):
    OVERALL = "overall"
    CODING = "coding"
    ACADEMICS = "academics"
    INNOVATION = "innovation"


class LeaderboardStudentItem(BaseModel):
    """Ranked student representation for the leaderboard."""

    model_config = ConfigDict(from_attributes=True)

    rank: int = Field(description="1-indexed rank within requested filter context")
    id: uuid.UUID
    name: str
    registration_number: str
    program: str
    branch: str
    batch: int
    cgpa: float
    github_username: Optional[str] = None
    github_score: float = 0.0
    leetcode_username: Optional[str] = None
    leetcode_score: float = 0.0
    composite_score: float = 0.0
    dimension_score: float = Field(
        description="Score specific to the active dimension (0.0 - 100.0)"
    )
    is_verified: bool = True


class PodiumResponse(BaseModel):
    """Top-3 podium rankers for current dimension and cohort."""

    dimension: LeaderboardDimension
    rank_1: Optional[LeaderboardStudentItem] = None
    rank_2: Optional[LeaderboardStudentItem] = None
    rank_3: Optional[LeaderboardStudentItem] = None


class LeaderboardResponse(BaseModel):
    """Paginated leaderboard list response."""

    items: List[LeaderboardStudentItem]
    total: int
    page: int
    size: int
    pages: int
    dimension: LeaderboardDimension


class MyRankResponse(BaseModel):
    """Live personal standing and percentile gap for authenticated student."""

    overall_rank: Optional[int] = None
    cohort_rank: Optional[int] = None
    total_verified: int
    cohort_total: int
    composite_score: float
    dimension_score: float
    points_to_next: Optional[float] = None
    program: str
    branch: str
    batch: int


class PublicStudentShowcase(BaseModel):
    """Verified student portfolio showcase viewable by logged-in users."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    registration_number: str
    program: str
    branch: str
    batch: int
    cgpa: float
    github_username: Optional[str] = None
    github_score: float = 0.0
    leetcode_username: Optional[str] = None
    leetcode_score: float = 0.0
    composite_score: float = 0.0
    overall_rank: Optional[int] = None
    cohort_rank: Optional[int] = None
    breakdown: Optional[Dict[str, Any]] = None

    certifications: List[CertificationResponse] = Field(default_factory=list)
    hackathons: List[HackathonResponse] = Field(default_factory=list)
    projects: List[ProjectResponse] = Field(default_factory=list)
    publications: List[PublicationResponse] = Field(default_factory=list)
    internships: List[InternshipResponse] = Field(default_factory=list)
    connected_accounts: List[ConnectedAccountResponse] = Field(default_factory=list)


class SemanticMatchRequest(BaseModel):
    """Query payload for hybrid NLP + composite-score student candidate matching."""

    query: str = Field(
        min_length=1,
        max_length=1000,
        description="Natural language query, project description, or tech stack",
    )
    program: Optional[str] = Field(
        default=None, description="Optional academic program filter (e.g. BTech)"
    )
    branch: Optional[str] = Field(
        default=None, description="Optional department branch filter (e.g. CSE)"
    )
    batch: Optional[int] = Field(
        default=None,
        ge=2000,
        le=2100,
        description="Optional graduation year batch filter",
    )
    limit: int = Field(
        default=10,
        ge=1,
        le=100,
        description="Maximum number of ranked student matches to return",
    )
    alpha: float = Field(
        default=0.6,
        ge=0.0,
        le=1.0,
        description="Blend weight between NLP semantic relevance (alpha) and composite score (1 - alpha)",
    )

    @field_validator("query", mode="before")
    @classmethod
    def strip_non_empty_query(cls, v: Any) -> str:
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped:
                raise ValueError("Query cannot be empty or whitespace only")
            return stripped
        raise ValueError("Query must be a non-empty string")

    @field_validator("program", "branch", mode="before")
    @classmethod
    def strip_optional_filter(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        stripped = str(v).strip()
        return stripped if stripped else None


class SemanticMatchItem(BaseModel):
    """Ranked candidate returned by semantic matching."""

    model_config = ConfigDict(from_attributes=True)

    rank: int = Field(description="1-indexed semantic match rank")
    id: uuid.UUID
    name: str
    registration_number: str
    program: str
    branch: str
    batch: int
    cgpa: float
    composite_score: float = 0.0
    semantic_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Hybrid BM25 + TF-IDF cosine relevance score (0.0 - 1.0)",
    )
    final_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Blended score combining semantic relevance and composite score",
    )
    matched_terms: List[str] = Field(default_factory=list)
    evidence_snippets: List[str] = Field(default_factory=list)


class SemanticMatchResponse(BaseModel):
    """Response envelope for semantic candidate search."""

    query: str
    alpha: float
    total_evaluated: int
    items: List[SemanticMatchItem]
