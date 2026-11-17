import pytest
from pydantic import ValidationError

from app.schemas.achievements import (
    CertificationCreate,
    HackathonCreate,
    InternshipCreate,
    MoocCourseCreate,
    ProjectCreate,
    PublicationCreate,
)
from app.schemas.student import StudentProfileUpdate


def test_student_profile_update_cgpa_bounds():
    """Verify CGPA must strictly be between 0.00 and 10.00."""
    # Valid CGPAs
    assert StudentProfileUpdate(cgpa=0.0).cgpa == 0.0
    assert StudentProfileUpdate(cgpa=10.0).cgpa == 10.0
    assert StudentProfileUpdate(cgpa=8.75).cgpa == 8.75

    # Invalid CGPA > 10.0
    with pytest.raises(ValidationError):
        StudentProfileUpdate(cgpa=10.01)

    # Invalid CGPA < 0.0
    with pytest.raises(ValidationError):
        StudentProfileUpdate(cgpa=-0.5)


def test_student_profile_update_github_username_pattern():
    """Verify GitHub username conforms to official GitHub username constraints."""
    # Valid usernames
    assert (
        StudentProfileUpdate(github_username="torvalds").github_username == "torvalds"
    )
    assert (
        StudentProfileUpdate(github_username="john-doe-2026").github_username
        == "john-doe-2026"
    )
    assert StudentProfileUpdate(github_username="a").github_username == "a"

    # Invalid: leading hyphen
    with pytest.raises(ValidationError):
        StudentProfileUpdate(github_username="-invalid")

    # Invalid: trailing hyphen
    with pytest.raises(ValidationError):
        StudentProfileUpdate(github_username="invalid-")

    # Invalid: special symbols
    with pytest.raises(ValidationError):
        StudentProfileUpdate(github_username="user@name!")


def test_achievement_schemas_validation_rules():
    """Verify numerical boundaries and required constraints on achievement models."""
    # 1. MOOC duration must be >= 1 hour
    assert (
        MoocCourseCreate(
            platform="edX",
            course_name="CS50",
            duration_hours=60,
        ).duration_hours
        == 60
    )

    with pytest.raises(ValidationError):
        MoocCourseCreate(
            platform="edX",
            course_name="CS50",
            duration_hours=0,  # Invalid: ge=1
        )

    # 2. Internship duration must be 1 to 36 months, stipend >= 0
    assert (
        InternshipCreate(
            company="Google",
            role="SWE Intern",
            duration_months=3,
            stipend_monthly=100000.0,
        ).duration_months
        == 3
    )

    with pytest.raises(ValidationError):
        InternshipCreate(
            company="Google",
            role="SWE Intern",
            duration_months=40,  # Invalid: le=36
        )

    with pytest.raises(ValidationError):
        InternshipCreate(
            company="Google",
            role="SWE Intern",
            duration_months=3,
            stipend_monthly=-500.0,  # Invalid: ge=0.0
        )

    # 3. Hackathon year bounds
    assert (
        HackathonCreate(
            name="Smart India Hackathon",
            organizer="AICTE",
            year=2026,
        ).year
        == 2026
    )

    with pytest.raises(ValidationError):
        HackathonCreate(
            name="Old Hackathon",
            organizer="AICTE",
            year=2010,  # Invalid: ge=2015
        )

    # 4. Certification title cannot be empty string
    with pytest.raises(ValidationError):
        CertificationCreate(title="", issuer="AWS")

    # 5. Publication impact factor cannot be negative
    with pytest.raises(ValidationError):
        PublicationCreate(
            title="Transformer Models",
            journal_or_conference="NeurIPS",
            year=2026,
            impact_factor=-1.2,
        )

    # 6. Project tech stack parses list of strings
    proj = ProjectCreate(
        title="Student Leaderboard",
        tech_stack=["FastAPI", "Next.js", "PostgreSQL", "Redis"],
    )
    assert len(proj.tech_stack) == 4
