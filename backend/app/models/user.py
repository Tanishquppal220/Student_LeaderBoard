import enum
import uuid
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimeStampedModel

if TYPE_CHECKING:
    from app.models.achievements import (
        AchievementClarification,
        Certification,
        Hackathon,
        Internship,
        LeadershipRole,
        MoocCourse,
        Project,
        Publication,
        Workshop,
    )
    from app.models.connected_account import ConnectedAccount


class UserRole(str, enum.Enum):
    STUDENT = "student"
    ADMIN = "admin"


class User(TimeStampedModel):
    """Core user account model handling authentication credentials and role authorization."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role_enum", native_enum=False),
        default=UserRole.STUDENT,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )

    def __init__(self, **kwargs):
        kwargs.setdefault("role", UserRole.STUDENT)
        kwargs.setdefault("is_active", True)
        super().__init__(**kwargs)

    # 1-to-1 relationship with StudentProfile
    student_profile: Mapped[Optional["StudentProfile"]] = relationship(
        "StudentProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class StudentProfile(TimeStampedModel):
    """Detailed student academic & profile information, linked 1-to-1 to a User."""

    __tablename__ = "student_profiles"
    __table_args__ = (
        Index("idx_students_composite_score", "composite_score"),
        Index("idx_students_academic", "program", "branch", "batch"),
        Index("idx_students_innovation_score", "innovation_score"),
        CheckConstraint(
            "registration_number ~ '^[0-9]+$'",
            name="check_registration_number_numeric",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
    )
    registration_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True,
        nullable=False,
    )
    program: Mapped[str] = mapped_column(
        String(50),
        index=True,
        nullable=False,
        default="BTech",
    )
    branch: Mapped[str] = mapped_column(
        String(50),
        index=True,
        nullable=False,
    )
    batch: Mapped[int] = mapped_column(
        Integer,
        index=True,
        nullable=False,
        default=2028,
    )
    cgpa: Mapped[float] = mapped_column(
        Numeric(4, 2),
        default=0.00,
        nullable=False,
    )
    github_username: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    github_score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    leetcode_username: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    leetcode_score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    composite_score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        index=True,
        nullable=False,
    )
    innovation_score: Mapped[float] = mapped_column(
        Float,
        default=0.0,
        nullable=False,
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        index=True,
        nullable=False,
    )

    def __init__(self, **kwargs):
        kwargs.setdefault("program", "BTech")
        kwargs.setdefault("batch", 2028)
        kwargs.setdefault("cgpa", 0.00)
        kwargs.setdefault("github_score", 0.0)
        kwargs.setdefault("composite_score", 0.0)
        kwargs.setdefault("innovation_score", 0.0)
        kwargs.setdefault("is_verified", False)
        super().__init__(**kwargs)

    @property
    def year(self) -> int:
        """Estimated academic year of study based on passing batch year."""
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

    # Back-reference to User
    user: Mapped["User"] = relationship(
        "User",
        back_populates="student_profile",
    )

    # 1-to-Many Relationships with Achievements (explicitly loaded via selectinload where needed)
    certifications: Mapped[List["Certification"]] = relationship(
        "Certification",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="select",
    )
    mooc_courses: Mapped[List["MoocCourse"]] = relationship(
        "MoocCourse",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="select",
    )
    hackathons: Mapped[List["Hackathon"]] = relationship(
        "Hackathon",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="select",
    )
    projects: Mapped[List["Project"]] = relationship(
        "Project",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="select",
    )
    publications: Mapped[List["Publication"]] = relationship(
        "Publication",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="select",
    )
    internships: Mapped[List["Internship"]] = relationship(
        "Internship",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="select",
    )
    workshops: Mapped[List["Workshop"]] = relationship(
        "Workshop",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="select",
    )
    leadership_roles: Mapped[List["LeadershipRole"]] = relationship(
        "LeadershipRole",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="select",
    )
    connected_accounts: Mapped[List["ConnectedAccount"]] = relationship(
        "ConnectedAccount",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="select",
    )
    clarifications: Mapped[List["AchievementClarification"]] = relationship(
        "AchievementClarification",
        back_populates="student",
        cascade="all, delete-orphan",
        lazy="select",
    )
