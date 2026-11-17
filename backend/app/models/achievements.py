import uuid
from datetime import date
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import JSON, Date, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import TimeStampedModel

if TYPE_CHECKING:
    from app.models.user import StudentProfile


class Certification(TimeStampedModel):
    """Student professional certifications (AWS, GCP, Coursera, etc.)."""

    __tablename__ = "certifications"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    issuer: Mapped[str] = mapped_column(String(150), nullable=False)
    issue_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    credential_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    student: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="certifications",
    )


class MoocCourse(TimeStampedModel):
    """Completed MOOC courses (NPTEL, edX, Coursera, etc.)."""

    __tablename__ = "mooc_courses"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    platform: Mapped[str] = mapped_column(String(100), nullable=False)
    course_name: Mapped[str] = mapped_column(String(200), nullable=False)
    duration_hours: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completion_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    certificate_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    student: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="mooc_courses",
    )


class Hackathon(TimeStampedModel):
    """Hackathon participations and awards."""

    __tablename__ = "hackathons"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    organizer: Mapped[str] = mapped_column(String(150), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    position: Mapped[str] = mapped_column(
        String(50),
        default="participant",
        nullable=False,
    )  # e.g., '1st', '2nd', '3rd', 'finalist', 'participant'
    prize_amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    student: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="hackathons",
    )


class Project(TimeStampedModel):
    """Software / hardware projects created by the student."""

    __tablename__ = "projects"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tech_stack: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    github_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    live_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    student: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="projects",
    )


class Publication(TimeStampedModel):
    """Academic / research papers and publications."""

    __tablename__ = "publications"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    journal_or_conference: Mapped[str] = mapped_column(String(250), nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    doi_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    impact_factor: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    student: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="publications",
    )


class Internship(TimeStampedModel):
    """Work and research internships completed by the student."""

    __tablename__ = "internships"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    company: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    duration_months: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    stipend_monthly: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    student: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="internships",
    )


class Workshop(TimeStampedModel):
    """Workshops and seminars attended or delivered."""

    __tablename__ = "workshops"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str] = mapped_column(
        String(50),
        default="attendee",
        nullable=False,
    )  # attendee, speaker, organizer
    date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    student: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="workshops",
    )


class LeadershipRole(TimeStampedModel):
    """Student club positions and leadership responsibilities."""

    __tablename__ = "leadership_roles"

    student_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    club_or_org: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    student: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="leadership_roles",
    )
