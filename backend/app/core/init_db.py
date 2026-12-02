import logging
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash, verify_password
from app.models.achievements import (
    Certification,
    Hackathon,
    Internship,
    LeadershipRole,
    MoocCourse,
    Project,
    Publication,
    Workshop,
)
from app.models.scoring import ScoringWeight
from app.models.user import StudentProfile, User, UserRole
from app.services.scoring import DEFAULT_WEIGHTS, recalculate_student_score

logger = logging.getLogger(__name__)

DEMO_ADMIN_EMAIL = "admin@university.edu"
DEMO_ADMIN_PASSWORD = "AdminSecretPassword123!"

DEMO_STUDENT_EMAIL = "demo_student@university.edu"
DEMO_STUDENT_PASSWORD = "SecurePassword123!"
DEMO_STUDENT_REG_NO = "20260001"


async def _seed_initial_admin(session: AsyncSession) -> None:
    """Seed or update the environment-configured initial admin user if configured."""
    email = settings.INITIAL_ADMIN_EMAIL.strip().lower()
    password = settings.INITIAL_ADMIN_PASSWORD

    if not email and not password:
        if settings.is_production:
            existing_admin_res = await session.execute(
                select(User.id).where(User.role == UserRole.ADMIN).limit(1)
            )
            if existing_admin_res.scalar_one_or_none() is None:
                logger.warning(
                    "Production environment has no admin user and "
                    "INITIAL_ADMIN_EMAIL/INITIAL_ADMIN_PASSWORD are not set."
                )
        return

    if not email or not password:
        logger.warning(
            "Both INITIAL_ADMIN_EMAIL and INITIAL_ADMIN_PASSWORD must be set "
            "to initialize the admin account; skipping."
        )
        return

    if settings.is_production and email in {
        DEMO_ADMIN_EMAIL.lower(),
        DEMO_STUDENT_EMAIL.lower(),
    }:
        logger.error(
            "Refusing to seed demo email %s as initial admin in production. "
            "Configure a distinct INITIAL_ADMIN_EMAIL.",
            email,
        )
        return

    if len(password) < 8:
        logger.warning(
            "INITIAL_ADMIN_PASSWORD is shorter than 8 characters; "
            "consider using a stronger password."
        )

    existing_res = await session.execute(
        select(User).where(func.lower(User.email) == email)
    )
    existing_user = existing_res.scalar_one_or_none()

    if existing_user is None:
        logger.info("Creating initial admin account from environment: %s", email)
        admin_user = User(
            email=email,
            password_hash=get_password_hash(password),
            role=UserRole.ADMIN,
            is_active=True,
        )
        session.add(admin_user)
        await session.flush()
        logger.info("Initial admin account created successfully: %s", email)
        return

    if existing_user.role != UserRole.ADMIN:
        logger.warning(
            "Cannot initialize admin account for %s: an existing non-admin "
            "account already uses this email.",
            email,
        )
        return

    if not existing_user.is_active:
        existing_user.is_active = True
        logger.info("Reactivated initial admin account: %s", email)

    if not verify_password(password, existing_user.password_hash):
        existing_user.password_hash = get_password_hash(password)
        logger.info("Updated password hash for initial admin account: %s", email)


async def init_db() -> None:
    """Initialize database baseline scoring weights, env admin, and (in dev) demo data."""
    async with AsyncSessionLocal() as session:
        if settings.is_production:
            logger.info(
                "Production environment active: skipping demo admin, demo student, "
                "and sample achievement seeding."
            )
        else:
            # 1. Seed Demo Admin
            admin_stmt = select(User).where(User.email == DEMO_ADMIN_EMAIL)
            admin_res = await session.execute(admin_stmt)
            admin_user = admin_res.scalar_one_or_none()

            if admin_user is None:
                logger.info("Seeding demo admin account: %s", DEMO_ADMIN_EMAIL)
                admin_user = User(
                    email=DEMO_ADMIN_EMAIL,
                    password_hash=get_password_hash(DEMO_ADMIN_PASSWORD),
                    role=UserRole.ADMIN,
                    is_active=True,
                )
                session.add(admin_user)
                await session.flush()
                logger.info("Demo admin user created successfully.")
            else:
                if not admin_user.is_active:
                    admin_user.is_active = True

            # 2. Seed Demo Student
            student_stmt = (
                select(User)
                .options(selectinload(User.student_profile))
                .where(User.email == DEMO_STUDENT_EMAIL)
            )
            student_res = await session.execute(student_stmt)
            student_user = student_res.scalar_one_or_none()

            if student_user is None:
                logger.info("Seeding demo student account: %s", DEMO_STUDENT_EMAIL)
                student_user = User(
                    email=DEMO_STUDENT_EMAIL,
                    password_hash=get_password_hash(DEMO_STUDENT_PASSWORD),
                    role=UserRole.STUDENT,
                    is_active=True,
                )
                session.add(student_user)
                await session.flush()

                # Create StudentProfile
                profile = StudentProfile(
                    user_id=student_user.id,
                    name="Demo Student",
                    registration_number=DEMO_STUDENT_REG_NO,
                    program="BTech",
                    branch="Computer Science & Engineering (CSE)",
                    batch=2026,
                    cgpa=8.85,
                    github_username="demo-student",
                    github_score=45.0,
                    composite_score=82.5,
                    is_verified=True,
                )
                session.add(profile)
                await session.flush()

                # Seed rich sample achievements for preview in student dashboard
                cert = Certification(
                    student_id=profile.id,
                    title="AWS Certified Solutions Architect - Associate",
                    issuer="Amazon Web Services (AWS)",
                    issue_date=date(2025, 2, 15),
                    credential_url="https://aws.amazon.com/verification",
                    score=880.0,
                )
                hackathon = Hackathon(
                    student_id=profile.id,
                    name="Global AI & Cloud Hackathon 2025",
                    organizer="Tech Innovators Council",
                    year=2025,
                    position="1st",
                    prize_amount=50000.0,
                )
                project = Project(
                    student_id=profile.id,
                    title="Real-Time Student Leaderboard System",
                    description="High-throughput full-stack analytics engine built with FastAPI, Redis, PostgreSQL, and React.",
                    tech_stack=[
                        "Python",
                        "FastAPI",
                        "PostgreSQL",
                        "Redis",
                        "TypeScript",
                        "Tailwind CSS",
                    ],
                    github_url="https://github.com/demo-student/student-leaderboard",
                    live_url="http://localhost:5173",
                )
                internship = Internship(
                    student_id=profile.id,
                    company="Stripe",
                    role="Backend Engineering Intern",
                    duration_months=6,
                    stipend_monthly=65000.0,
                )
                pub = Publication(
                    student_id=profile.id,
                    title="Scalable Multi-Dimensional Ranking via Distributed Caching",
                    journal_or_conference="IEEE International Conference on Distributed Systems",
                    year=2025,
                    doi_url="https://doi.org/10.1109/ICDCS.2025.12345",
                    impact_factor=3.85,
                )
                role = LeadershipRole(
                    student_id=profile.id,
                    club_or_org="ACM Student Chapter",
                    role="Lead Technical Coordinator",
                    start_date=date(2024, 8, 1),
                    description="Mentoring junior students in competitive programming and cloud computing systems.",
                )
                course = MoocCourse(
                    student_id=profile.id,
                    platform="Coursera / DeepLearning.AI",
                    course_name="Machine Learning Specialization",
                    duration_hours=64,
                    completion_date=date(2024, 11, 20),
                    certificate_url="https://coursera.org/verify/ML-DEMO-2024",
                )
                workshop = Workshop(
                    student_id=profile.id,
                    name="Modern Event-Driven Microservices with Kafka",
                    role="attendee",
                    date=date(2025, 1, 10),
                )

                session.add_all(
                    [cert, hackathon, project, internship, pub, role, course, workshop]
                )
                logger.info("Demo student seeded with achievements portfolio.")
            else:
                if not student_user.is_active:
                    student_user.is_active = True

        # 3. Ensure environment-configured initial admin account exists (if set)
        await _seed_initial_admin(session)

        # 4. Ensure baseline ScoringWeight exists
        sw_stmt = select(ScoringWeight).where(ScoringWeight.is_active.is_(True))
        sw_res = await session.execute(sw_stmt)
        active_sw = sw_res.scalar_one_or_none()
        if not active_sw:
            active_sw = ScoringWeight(
                version=1,
                weights=DEFAULT_WEIGHTS,
                is_active=True,
                notes="Default baseline scoring formula (Sprint 3)",
            )
            session.add(active_sw)
            logger.info("Baseline scoring formula seeded.")

        await session.commit()

        if not settings.is_production:
            # Recalculate demo student score
            demo_prof_stmt = select(StudentProfile).where(
                StudentProfile.registration_number == DEMO_STUDENT_REG_NO
            )
            demo_prof_res = await session.execute(demo_prof_stmt)
            demo_prof = demo_prof_res.scalar_one_or_none()
            if demo_prof:
                await recalculate_student_score(demo_prof.id, session)

        logger.info("Database initialization completed successfully.")
