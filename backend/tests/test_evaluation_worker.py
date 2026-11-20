import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.achievements import Project, VerificationStatus
from app.workers.evaluation_worker import EvaluationWorker


async def _register_student(client: AsyncClient, prefix: str):
    suffix = uuid.uuid4().hex[:6]
    email = f"{prefix}.{suffix}@univ.edu"
    password = "Password123!"
    reg_num = f"2026{int(uuid.uuid4().int % 1000000):06d}"

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": f"Student {prefix}",
            "registration_number": reg_num,
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    token = login_res.json()["access_token"]
    profile_res = await client.get(
        "/api/v1/students/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    student_id = profile_res.json()["id"]
    return {"Authorization": f"Bearer {token}"}, student_id


@pytest.mark.asyncio
async def test_evaluation_worker_process_project_job(client: AsyncClient):
    headers, student_id = await _register_student(client, "worker_test")

    # Create a project
    proj_res = await client.post(
        "/api/v1/students/me/projects",
        headers=headers,
        json={
            "title": "Cloud Distributed Worker",
            "description": "High throughput task worker using Redis Streams and Bedrock",
            "tech_stack": ["FastAPI", "Redis", "Python"],
            "github_url": "https://github.com/student/cloud-worker",
        },
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]

    # Initialize worker and process job directly
    worker = EvaluationWorker(consumer_name="test-worker", concurrency=2)

    job_payload = {
        "achievement_type": "project",
        "achievement_id": str(proj_id),
        "student_id": str(student_id),
        "action": "evaluate",
    }

    await worker.process_job("test-msg-123", job_payload)

    # Verify database state after processing
    async with AsyncSessionLocal() as session:
        stmt = select(Project).where(Project.id == uuid.UUID(proj_id))
        result = await session.execute(stmt)
        project = result.scalar_one_or_none()

        assert project is not None
        assert project.verification_status == VerificationStatus.VERIFIED.value
        assert project.score_awarded is not None
        assert project.score_awarded >= 15.0
        assert project.confidence_score is not None
        assert project.confidence_score > 0.8
        assert project.ai_evaluation is not None
        assert "AI_ENGINE" in project.verified_by
        assert project.verified_at is not None


@pytest.mark.asyncio
async def test_evaluation_worker_needs_clarification_triage(client: AsyncClient):
    headers, student_id = await _register_student(client, "clarify_worker")

    # Create a project
    proj_res = await client.post(
        "/api/v1/students/me/projects",
        headers=headers,
        json={
            "title": "Ambiguous Prototype",
            "description": "Simple prototype with minimal commits",
            "tech_stack": ["Python"],
        },
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]

    # Mock an evaluation result in the 60-84% confidence range
    from unittest.mock import patch

    from app.core.llm.mock_provider import MockLLMProvider
    from app.models.achievements import AchievementClarification

    custom_mock = {
        "tier": 2,
        "score_awarded": 15.0,
        "confidence_score": 0.72,
        "fraud_flag": False,
        "justification": "Repository lacks tests and deployment proof.",
        "clarification_prompt": "Please provide repository commit logs or a working demo link.",
    }

    worker = EvaluationWorker(consumer_name="test-worker-clarify", concurrency=1)
    job_payload = {
        "achievement_type": "project",
        "achievement_id": str(proj_id),
        "student_id": str(student_id),
    }

    with patch(
        "app.services.evaluators.project_evaluator.get_llm_client",
        return_value=MockLLMProvider(custom_mock),
    ):
        await worker.process_job("test-msg-clarify", job_payload)

    # Verify status is NEEDS_CLARIFICATION and inquiry was saved in DB
    async with AsyncSessionLocal() as session:
        p_stmt = select(Project).where(Project.id == uuid.UUID(proj_id))
        project = (await session.execute(p_stmt)).scalar_one_or_none()
        assert (
            project.verification_status == VerificationStatus.NEEDS_CLARIFICATION.value
        )
        assert project.score_awarded is None

        c_stmt = select(AchievementClarification).where(
            AchievementClarification.achievement_id == uuid.UUID(proj_id)
        )
        clarification = (await session.execute(c_stmt)).scalar_one_or_none()
        assert clarification is not None
        assert clarification.sender == "AI_AGENT"
        assert "working demo link" in clarification.message
