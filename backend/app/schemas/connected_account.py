import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.connected_account import PlatformType, SyncStatus


class ConnectedAccountResponse(BaseModel):
    """Full serialization of a connected external platform account."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    student_id: uuid.UUID
    platform: PlatformType
    username: str
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None
    profile_url: str
    is_verified: bool
    metrics: Dict[str, Any] = Field(default_factory=dict)
    score: float
    sync_status: SyncStatus
    last_synced_at: Optional[datetime] = None
    sync_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class LeetCodeConnectRequest(BaseModel):
    """Payload to connect a LeetCode account via handle."""

    username: str = Field(min_length=1, max_length=100, description="LeetCode username")


class GitHubOAuthCallbackRequest(BaseModel):
    """Payload returning authorization code from GitHub OAuth redirect."""

    code: str = Field(min_length=1, description="OAuth authorization code")
    state: Optional[str] = None


class PlatformSyncResponse(BaseModel):
    """Result of an on-demand synchronization request."""

    platform: PlatformType
    username: str
    score: float
    composite_score: float
    sync_status: SyncStatus
    last_synced_at: datetime
    cooldown_remaining_seconds: int = 0
    metrics: Dict[str, Any] = Field(default_factory=dict)


class GitHubRepoSummary(BaseModel):
    """Summary of a GitHub repository available for one-click project import."""

    id: int
    name: str
    full_name: str
    html_url: str
    description: Optional[str] = None
    homepage: Optional[str] = None
    language: Optional[str] = None
    topics: List[str] = Field(default_factory=list)
    stargazers_count: int = 0
    forks_count: int = 0
    private: bool = False
    fork: bool = False
    default_branch: str = "main"
    updated_at: Optional[str] = None


class GitHubReposResponse(BaseModel):
    """List of repositories fetched from the student's connected GitHub account."""

    connected: bool
    username: Optional[str] = None
    repos: List[GitHubRepoSummary] = Field(default_factory=list)
