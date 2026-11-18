import uuid

from app.models import (
    Base,
    Certification,
    Hackathon,
    LeadershipRole,
    MoocCourse,
    Project,
    ScoringWeight,
    StudentProfile,
    User,
    UserRole,
)


def test_models_metadata_registered():
    """Verify that all core application models are registered in Base metadata."""
    registered_tables = Base.metadata.tables.keys()
    expected_tables = {
        "users",
        "student_profiles",
        "certifications",
        "mooc_courses",
        "hackathons",
        "projects",
        "publications",
        "internships",
        "workshops",
        "leadership_roles",
        "scoring_weights",
    }
    for table in expected_tables:
        assert table in registered_tables, (
            f"Table {table} not registered in Base.metadata"
        )


def test_column_defaults_configured():
    """Verify that column defaults are configured correctly at the schema level."""
    # User defaults
    assert User.__table__.c.is_active.default.arg is True
    assert User.__table__.c.role.default.arg == UserRole.STUDENT

    # StudentProfile defaults
    assert StudentProfile.__table__.c.is_verified.default.arg is False
    assert StudentProfile.__table__.c.composite_score.default.arg == 0.0
    assert StudentProfile.__table__.c.github_score.default.arg == 0.0
    assert StudentProfile.__table__.c.cgpa.default.arg == 0.00

    # ScoringWeight defaults
    assert ScoringWeight.__table__.c.is_active.default.arg is False


def test_user_and_student_profile_instantiation():
    """Test manual model instantiation with attributes."""
    user = User(
        email="student@university.edu",
        password_hash="hashed_pw_placeholder",
        role=UserRole.STUDENT,
        is_active=True,
    )
    assert user.email == "student@university.edu"
    assert user.role == UserRole.STUDENT
    assert user.is_active is True

    profile = StudentProfile(
        user_id=uuid.uuid4(),
        name="Alice Kumar",
        registration_number="20260001",
        program="BTech",
        branch="Computer Science",
        batch=2026,
        cgpa=9.25,
        github_username="alice-k",
        composite_score=0.0,
        is_verified=False,
    )
    assert profile.name == "Alice Kumar"
    assert profile.registration_number == "20260001"
    assert profile.program == "BTech"
    assert profile.batch == 2026
    assert profile.cgpa == 9.25
    assert profile.is_verified is False  # Verification invariant
    assert profile.composite_score == 0.0
    assert profile.github_score == 0.0


def test_achievement_models_instantiation():
    """Test instantiation of achievement entities linked to a student."""
    student_id = uuid.uuid4()

    cert = Certification(
        student_id=student_id,
        title="AWS Certified Solutions Architect",
        issuer="Amazon Web Services",
        score=875.0,
    )
    assert cert.title == "AWS Certified Solutions Architect"
    assert cert.score == 875.0

    mooc = MoocCourse(
        student_id=student_id,
        platform="Coursera",
        course_name="Deep Learning Specialization",
        duration_hours=120,
    )
    assert mooc.duration_hours == 120

    hackathon = Hackathon(
        student_id=student_id,
        name="HackNation 2026",
        organizer="Major League Hacking",
        year=2026,
        position="1st",
        prize_amount=50000.0,
    )
    assert hackathon.position == "1st"

    project = Project(
        student_id=student_id,
        title="Autonomous Drone Delivery",
        tech_stack=["Python", "ROS2", "OpenCV"],
        github_url="https://github.com/alice/drone",
    )
    assert "ROS2" in project.tech_stack

    leadership = LeadershipRole(
        student_id=student_id,
        club_or_org="ACM Student Chapter",
        role="President",
    )
    assert leadership.role == "President"


def test_scoring_weight_model():
    """Test instantiation and defaults of the scoring weight configuration model."""
    weights = ScoringWeight(
        version=1,
        weights={
            "cgpa": 30.0,
            "certifications": 15.0,
            "mooc": 10.0,
            "hackathons": 15.0,
            "github": 10.0,
            "projects": 10.0,
            "publications": 5.0,
            "internships": 5.0,
        },
        is_active=True,
        notes="Sprint 1 default weights",
    )
    assert weights.version == 1
    assert weights.is_active is True
    assert weights.weights["cgpa"] == 30.0
