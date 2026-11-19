import enum
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimeStampedModel

if TYPE_CHECKING:
    from app.models.user import StudentProfile


class PlatformType(str, enum.Enum):
    GITHUB = "github"
    LEETCODE = "leetcode"
    CODEFORCES = "codeforces"
    CODECHEF = "codechef"


class SyncStatus(str, enum.Enum):
    SYNCED = "synced"
    SYNCING = "syncing"
    FAILED = "failed"
    PENDING = "pending"


class ConnectedAccount(TimeStampedModel):
    """External coding and platform accounts connected to a student profile."""

    __tablename__ = "connected_accounts"
    __table_args__ = (
        UniqueConstraint("student_id", "platform", name="uq_student_platform"),
        Index("idx_connected_account_platform_user", "platform", "username"),
    )

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    platform: Mapped[PlatformType] = mapped_column(
        Enum(PlatformType, name="platform_type_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    username: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    display_name: Mapped[Optional[str]] = mapped_column(
        String(150),
        nullable=True,
    )
    avatar_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    profile_url: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
    )
    access_token: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    metrics: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    sync_status: Mapped[SyncStatus] = mapped_column(
        Enum(SyncStatus, name="sync_status_enum", native_enum=False),
        default=SyncStatus.PENDING,
        nullable=False,
    )
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    sync_error: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )

    def __init__(self, **kwargs):
        kwargs.setdefault("is_verified", False)
        kwargs.setdefault("metrics", {})
        kwargs.setdefault("score", 0.0)
        kwargs.setdefault("sync_status", SyncStatus.PENDING)
        super().__init__(**kwargs)

    # Back-reference to StudentProfile
    student: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="connected_accounts",
    )
