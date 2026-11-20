import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token, get_password_hash
from app.models.achievements import (
    AchievementClarification,
    Project,
    VerificationStatus,
)
from app.models.user import User, UserRole
from app.schemas.achievements import (
    HackathonCreate,
    InternshipCreate,
    ProjectCreate,
    PublicationCreate,
)


@pytest.mark.asyncio
async def test_schema_resilient_aliases():
    """Verify that Pydantic models cleanly accept string tech_stack and alias fields."""
    # 1. ProjectCreate with string tech_stack and legacy repo_url / demo_url
    proj = ProjectCreate.model_validate(
        {
            "title": "Autonomous Drone Fleet",
            "description": "ROS 2 drone swarm system",
            "tech_stack": "Python, ROS2, C++, Docker",
            "repo_url": "https://github.com/student/drone-fleet",
            "demo_url": "https://drone.example.com",
        }
    )
    assert proj.tech_stack == ["Python", "ROS2", "C++", "Docker"]
    assert str(proj.github_url) == "https://github.com/student/drone-fleet"
    assert str(proj.live_url) == "https://drone.example.com/"

    # 2. HackathonCreate with event_name alias and default year
    hack = HackathonCreate.model_validate(
        {
            "event_name": "Smart India Hackathon 2026",
            "project_title": "AI Disaster Management",
            "position": "1st Place",
        }
    )
    assert hack.name in ["Smart India Hackathon 2026", "AI Disaster Management"]
    assert hack.year >= 2025

    # 3. InternshipCreate with company_name alias
    intern = InternshipCreate.model_validate(
        {
            "company_name": "Google",
            "role": "SWE Intern",
            "duration_months": 3,
        }
    )
    assert intern.company == "Google"

    # 4. PublicationCreate with doi_or_url alias
    pub = PublicationCreate.model_validate(
        {
            "title": "Low-Latency Consensus",
            "journal_or_conference": "IEEE Cloud 2026",
            "doi_or_url": "https://doi.org/10.1109/CLOUD.2026.123",
        }
    )
    assert "doi.org" in str(pub.doi_url)


@pytest.mark.asyncio
async def test_student_clarification_flow(client: AsyncClient):
    """Verify student GET/POST clarification dialogue for an achievement."""
    # 1. Register student
    suffix = uuid.uuid4().hex[:6]
    email = f"student.{suffix}@univ.edu"
    password = "StrongPassword123!"
    reg_number = f"2026{int(uuid.uuid4().int % 1000000):06d}"

    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "Clarification Test Student",
            "registration_number": reg_number,
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
            "cgpa": 8.8,
        },
    )
    assert reg_resp.status_code == 201

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Add Project (intercept evaluation worker to control state)
    with patch(
        "app.api.v1.students.enqueue_evaluation_job", new_callable=AsyncMock
    ) as mock_enqueue:
        mock_enqueue.return_value = "dummy-id"
        proj_resp = await client.post(
            "/api/v1/students/me/projects",
            headers=headers,
            json={
                "title": "Distributed Ledger",
                "tech_stack": "Rust, Actix",
                "repo_url": "https://github.com/test/ledger",
            },
        )
    assert proj_resp.status_code == 201
    proj_id = proj_resp.json()["id"]

    # 3. Post an inquiry (as AI agent) into the database
    async with AsyncSessionLocal() as session:
        p_res = await session.execute(
            select(Project).where(Project.id == uuid.UUID(proj_id))
        )
        p = p_res.scalar_one()
        p.verification_status = VerificationStatus.NEEDS_CLARIFICATION.value

        ai_msg = AchievementClarification(
            achievement_type="project",
            achievement_id=p.id,
            student_id=p.student_id,
            sender="AI_AGENT",
            message="Please provide a demo video or test coverage report.",
        )
        session.add(ai_msg)
        await session.commit()

    # 4. Student queries clarifications
    get_res = await client.get(
        f"/api/v1/students/me/projects/{proj_id}/clarifications",
        headers=headers,
    )
    assert get_res.status_code == 200
    msgs = get_res.json()
    assert len(msgs) == 1
    assert msgs[0]["sender"] == "AI_AGENT"
    assert "demo video" in msgs[0]["message"]

    # 5. Student posts reply
    with patch(
        "app.api.v1.students.enqueue_evaluation_job", new_callable=AsyncMock
    ) as mock_re_eval:
        mock_re_eval.return_value = "dummy-re-eval-id"
        post_res = await client.post(
            f"/api/v1/students/me/projects/{proj_id}/clarifications",
            headers=headers,
            json={
                "message": "Here is the Loom demo video: https://loom.com/share/abc",
                "supporting_url": "https://loom.com/share/abc",
            },
        )
    assert post_res.status_code == 201
    data = post_res.json()
    assert data["sender"] == "STUDENT"
    assert "Loom demo video" in data["message"]


@pytest.mark.asyncio
async def test_admin_triage_queue_and_actions(client: AsyncClient):
    """Verify admin triage queue listing and 1-click Approve / Request / Reject actions."""
    # 1. Seed Admin
    admin_id = uuid.uuid4()
    async with AsyncSessionLocal() as session:
        admin_user = User(
            id=admin_id,
            email=f"admin.{uuid.uuid4().hex[:6]}@univ.edu",
            password_hash=get_password_hash("AdminPass123!"),
            role=UserRole.ADMIN,
        )
        session.add(admin_user)
        await session.commit()

    admin_token = create_access_token(data={"sub": str(admin_id), "role": "admin"})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 2. Register a student and add a project
    suffix = uuid.uuid4().hex[:6]
    s_email = f"student.{suffix}@univ.edu"
    s_password = "StrongPassword123!"
    reg_number = f"2026{int(uuid.uuid4().int % 1000000):06d}"

    s_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": s_email,
            "password": s_password,
            "name": "Triage Test Student",
            "registration_number": reg_number,
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
            "cgpa": 9.2,
        },
    )
    assert s_resp.status_code == 201

    s_login = await client.post(
        "/api/v1/auth/login",
        json={"email": s_email, "password": s_password},
    )
    s_token = s_login.json()["access_token"]
    s_headers = {"Authorization": f"Bearer {s_token}"}

    with patch("app.api.v1.students.enqueue_evaluation_job", new_callable=AsyncMock):
        p_resp = await client.post(
            "/api/v1/students/me/projects",
            headers=s_headers,
            json={
                "title": "Quantum Simulator",
                "tech_stack": ["Qiskit", "Python"],
                "github_url": "https://github.com/test/quantum",
            },
        )
    proj_id = p_resp.json()["id"]

    # Set status to FLAGGED_FOR_REVIEW in DB
    async with AsyncSessionLocal() as session:
        p_res = await session.execute(
            select(Project).where(Project.id == uuid.UUID(proj_id))
        )
        p = p_res.scalar_one()
        p.verification_status = VerificationStatus.FLAGGED_FOR_REVIEW.value
        p.confidence_score = 0.55
        p.score_awarded = 15.0
        await session.commit()

    # 3. Admin fetches triage queue
    q_resp = await client.get("/api/v1/admin/triage/queue", headers=admin_headers)
    assert q_resp.status_code == 200
    items = q_resp.json()
    target_item = next((i for i in items if i["id"] == proj_id), None)
    assert target_item is not None
    assert target_item["student_name"] == "Triage Test Student"
    assert target_item["title"] == "Quantum Simulator"
    assert target_item["verification_status"] == "FLAGGED_FOR_REVIEW"

    # 4. Admin 1-click action: REQUEST_CLARIFICATION
    req_resp = await client.post(
        f"/api/v1/admin/triage/projects/{proj_id}/action",
        headers=admin_headers,
        json={
            "action": "REQUEST_CLARIFICATION",
            "clarification_prompt": "Please verify your author email in the git log.",
        },
    )
    assert req_resp.status_code == 200
    assert req_resp.json()["verification_status"] == "NEEDS_CLARIFICATION"

    # 5. Admin 1-click action: APPROVE
    appr_resp = await client.post(
        f"/api/v1/admin/triage/projects/{proj_id}/action",
        headers=admin_headers,
        json={
            "action": "APPROVE",
            "score_override": 45.0,
            "notes": "Verified by department chair.",
        },
    )
    assert appr_resp.status_code == 200
    assert appr_resp.json()["verification_status"] == "VERIFIED"
    assert appr_resp.json()["score_awarded"] == 45.0
