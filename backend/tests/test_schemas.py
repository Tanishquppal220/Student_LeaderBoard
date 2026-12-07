import uuid
from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas.achievements import (
    CertificationCreate,
    HackathonCreate,
    InternshipCreate,
    InternshipResponse,
    LeadershipRoleCreate,
    MoocCourseCreate,
    ProjectCreate,
    PublicationCreate,
)
from app.schemas.auth import UserRegister
from app.schemas.student import StudentProfileUpdate


def test_student_profile_update_cgpa_bounds_and_rounding():
    """Verify CGPA must strictly be between 0.00 and 10.00 and rounds to 2 decimals."""
    assert StudentProfileUpdate(cgpa=0.0).cgpa == 0.0
    assert StudentProfileUpdate(cgpa=10.0).cgpa == 10.0
    assert StudentProfileUpdate(cgpa=8.756).cgpa == 8.76

    with pytest.raises(ValidationError):
        StudentProfileUpdate(cgpa=10.01)

    with pytest.raises(ValidationError):
        StudentProfileUpdate(cgpa=-0.5)


def test_student_profile_update_github_username_pattern_and_sanitization():
    """Verify GitHub username conforms to constraints and trims whitespace."""
    assert (
        StudentProfileUpdate(github_username="torvalds").github_username == "torvalds"
    )
    assert (
        StudentProfileUpdate(github_username="  john-doe-2026  ").github_username
        == "john-doe-2026"
    )
    assert StudentProfileUpdate(github_username="a").github_username == "a"

    # Leading hyphen
    with pytest.raises(ValidationError):
        StudentProfileUpdate(github_username="-invalid")

    # Trailing hyphen
    with pytest.raises(ValidationError):
        StudentProfileUpdate(github_username="invalid-")

    # Special symbols
    with pytest.raises(ValidationError):
        StudentProfileUpdate(github_username="user@name!")


def test_string_sanitization_and_whitespace_rejection():
    """Verify text fields reject whitespace-only strings and strip padding."""
    with pytest.raises(ValidationError):
        StudentProfileUpdate(name="   ")

    with pytest.raises(ValidationError):
        CertificationCreate(title="   ", issuer="AWS")

    cert = CertificationCreate(title="  Solutions Architect  ", issuer="  AWS  ")
    assert cert.title == "Solutions Architect"
    assert cert.issuer == "AWS"


def test_http_url_validation_on_achievements():
    """Verify HttpUrl validates authentic URLs and rejects malformed strings."""
    # Valid HTTPS URL
    cert = CertificationCreate(
        title="AWS Cert",
        issuer="AWS",
        credential_url="https://aws.amazon.com/verify/12345",
    )
    assert str(cert.credential_url).startswith("https://aws.amazon.com/")

    # Invalid URL string
    with pytest.raises(ValidationError):
        CertificationCreate(
            title="AWS Cert",
            issuer="AWS",
            credential_url="not-a-valid-url",
        )

    # Empty string should gracefully convert to None
    cert_empty_url = CertificationCreate(
        title="AWS Cert",
        issuer="AWS",
        credential_url="",
    )
    assert cert_empty_url.credential_url is None


def test_model_validator_date_ranges():
    """Verify cross-field date validation (model_validator)."""
    # 1. Certification: expiry_date cannot be earlier than issue_date
    with pytest.raises(ValidationError) as exc_info:
        CertificationCreate(
            title="GCP Architect",
            issuer="Google",
            issue_date=date(2026, 5, 1),
            expiry_date=date(2026, 4, 1),  # Earlier than issue date!
        )
    assert "Expiry date cannot be earlier than issue date" in str(exc_info.value)

    # Valid dates
    valid_cert = CertificationCreate(
        title="GCP Architect",
        issuer="Google",
        issue_date=date(2026, 1, 1),
        expiry_date=date(2029, 1, 1),
    )
    assert valid_cert.expiry_date > valid_cert.issue_date

    # 2. LeadershipRole: end_date cannot be earlier than start_date
    with pytest.raises(ValidationError) as exc_info:
        LeadershipRoleCreate(
            club_or_org="Robotics Club",
            role="Lead",
            start_date=date(2026, 6, 1),
            end_date=date(2026, 1, 1),  # Earlier!
        )
    assert "End date cannot be earlier than start date" in str(exc_info.value)


def test_user_register_schema_validators():
    """Verify UserRegister schema validates email, strips fields, and enforces numeric registration number."""
    reg = UserRegister(
        email="  Student.Test@Univ.Edu  ",
        password="Password123!",
        name="  Arjun Patel  ",
        registration_number="  20261234  ",
        program="  BTech  ",
        branch="  CSE  ",
        batch=2028,
        cgpa=9.333,
    )
    assert (
        reg.email == "Student.Test@univ.edu"
    )  # EmailStr normalizes domain to lowercase
    assert reg.name == "Arjun Patel"
    assert reg.registration_number == "20261234"
    assert reg.program == "BTech"
    assert reg.branch == "CSE"
    assert reg.batch == 2028
    assert reg.cgpa == 9.33

    # Rejection of non-numeric registration number
    with pytest.raises(ValidationError) as exc_info:
        UserRegister(
            email="valid@univ.edu",
            password="Password123!",
            name="Valid Name",
            registration_number="ABC-2026",
            branch="CSE",
            batch=2028,
        )
    assert "numeric digits only" in str(exc_info.value).lower()


def test_achievement_schemas_numerical_boundaries():
    """Verify numerical boundaries (PositiveInt, NonNegativeFloat)."""
    # MOOC duration must be >= 1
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
            duration_hours=0,
        )

    # Internship duration 1..36, stipend >= 0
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
            duration_months=40,
        )

    with pytest.raises(ValidationError):
        InternshipCreate(
            company="Google",
            role="SWE Intern",
            duration_months=3,
            stipend_monthly=-500.0,
        )

    # Hackathon year bounds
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
            year=2010,
        )

    # Publication impact factor non-negative
    with pytest.raises(ValidationError):
        PublicationCreate(
            title="Transformer Models",
            journal_or_conference="NeurIPS",
            year=2026,
            impact_factor=-1.2,
        )

    # Project tech stack strips items
    proj = ProjectCreate(
        title="Student Leaderboard",
        tech_stack=["  FastAPI  ", "Next.js", " "],
    )
    assert proj.tech_stack == ["FastAPI", "Next.js"]

    # Project tech stack parses comma-separated strings and URL aliases
    proj_str = ProjectCreate.model_validate(
        {
            "title": "Cloud Stream Ingest",
            "tech_stack": "Python, FastAPI, Redis, Docker",
            "repo_url": "https://github.com/test/cloud-stream",
            "demo_url": "https://stream.demo.app",
        }
    )
    assert proj_str.tech_stack == ["Python", "FastAPI", "Redis", "Docker"]
    assert str(proj_str.github_url) == "https://github.com/test/cloud-stream"
    assert "https://stream.demo.app" in str(proj_str.live_url)

    # ProjectCreate derives title from github_url when title is omitted
    proj_repo_only = ProjectCreate.model_validate(
        {"github_url": "https://github.com/test/distributed-kv-store"}
    )
    assert proj_repo_only.title == "distributed-kv-store"
    assert proj_repo_only.live_url is None

    # ProjectCreate rejects when both title and github_url are missing
    with pytest.raises(ValidationError):
        ProjectCreate(description="Missing both title and URL")


def test_internship_create_and_response_extended_fields():
    """Verify InternshipCreate defaults, validation, and InternshipResponse serialization."""
    # Backward-compatible minimal payload uses safe defaults
    legacy = InternshipCreate(company="Google", role="SWE Intern")
    assert legacy.entry_type == "internship"
    assert legacy.proof_stage == "offer_letter"
    assert legacy.duration_months == 3
    assert legacy.start_date is None
    assert legacy.end_date is None
    assert legacy.ctc_annual is None
    assert legacy.work_summary is None
    assert legacy.lor_document_path is None
    assert legacy.lor_document_hash is None
    assert legacy.lor_document_mime_type is None

    # Extended job_offer + completion/payslip fields & whitespace sanitization
    extended = InternshipCreate(
        company="Stripe",
        role="Backend Engineer",
        entry_type="job_offer",
        proof_stage="payslip",
        start_date=date(2026, 6, 1),
        end_date=date(2026, 6, 1),
        duration_months=6,
        stipend_monthly=0.0,
        ctc_annual=2400000.0,
        work_summary="  Built payment ledger microservices.  ",
        lor_document_path="uploads/lor.pdf",
        lor_document_hash="a" * 64,
        lor_document_mime_type="application/pdf",
    )
    assert extended.entry_type == "job_offer"
    assert extended.proof_stage == "payslip"
    assert extended.ctc_annual == 2400000.0
    assert extended.work_summary == "Built payment ledger microservices."
    assert extended.lor_document_path == "uploads/lor.pdf"

    # Whitespace-only work_summary converts to None
    blank_summary = InternshipCreate(
        company="Stripe",
        role="SWE Intern",
        work_summary="   ",
    )
    assert blank_summary.work_summary is None

    # Invalid entry_type & proof_stage rejected
    with pytest.raises(ValidationError):
        InternshipCreate(company="Stripe", role="SWE", entry_type="freelance")

    with pytest.raises(ValidationError):
        InternshipCreate(company="Stripe", role="SWE", proof_stage="tweet")

    # Negative ctc_annual rejected
    with pytest.raises(ValidationError):
        InternshipCreate(company="Stripe", role="SWE", ctc_annual=-1000.0)

    # work_summary > 4000 chars rejected
    with pytest.raises(ValidationError):
        InternshipCreate(company="Stripe", role="SWE", work_summary="x" * 4001)

    # end_date < start_date rejected
    with pytest.raises(ValidationError) as exc_info:
        InternshipCreate(
            company="Stripe",
            role="SWE",
            start_date=date(2026, 7, 1),
            end_date=date(2026, 6, 1),
        )
    assert "End date cannot be earlier than start date" in str(exc_info.value)

    # Response schema supports full payload
    now = datetime.now(timezone.utc)
    resp = InternshipResponse(
        id=uuid.uuid4(),
        student_id=uuid.uuid4(),
        created_at=now,
        updated_at=now,
        **extended.model_dump(),
    )
    assert resp.entry_type == "job_offer"
    assert resp.proof_stage == "payslip"
    assert resp.ctc_annual == 2400000.0
    assert resp.lor_document_hash == "a" * 64
