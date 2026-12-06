import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.achievements import (
    AchievementClarification,
    Project,
    VerificationStatus,
)
from app.services.evaluators.github_crawler import GitHubCrawlError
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

    crawl_payload = {
        "owner": "student",
        "repo": "cloud-worker",
        "branch": "main",
        "file_count": 8,
        "signals": {"has_tests": True, "has_docker": True},
        "sampled_files": ["app/main.py"],
        "samples": {"app/main.py": "from fastapi import FastAPI\napp = FastAPI()"},
    }

    with patch(
        "app.services.evaluators.github_crawler.GitHubCrawler.crawl_repository",
        new=AsyncMock(return_value=crawl_payload),
    ):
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
        assert project.ai_evaluation.get("inspected_files") == ["app/main.py"]
        assert len(project.ai_evaluation.get("stage_history", [])) >= 2
        assert "AI_ENGINE" in project.verified_by
        assert project.verified_at is not None


@pytest.mark.asyncio
async def test_evaluation_worker_handles_github_crawl_error(client: AsyncClient):
    headers, student_id = await _register_student(client, "worker_gh_err")

    proj_res = await client.post(
        "/api/v1/students/me/projects",
        headers=headers,
        json={
            "title": "Private or Missing Repo",
            "description": "Repo returning 404 from GitHub",
            "tech_stack": ["Python"],
            "github_url": "https://github.com/student/nonexistent-repo-404",
        },
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]

    worker = EvaluationWorker(consumer_name="test-worker-err", concurrency=1)
    captured_events = []

    async def capture_pub(event_type: str, data: dict):
        captured_events.append((event_type, data))
        return True

    with (
        patch(
            "app.services.evaluators.github_crawler.GitHubCrawler.crawl_repository",
            new=AsyncMock(
                side_effect=GitHubCrawlError(
                    "GitHub repository not found (HTTP 404).",
                    error_type="not_found",
                    status_code=404,
                    repo_url="https://github.com/student/nonexistent-repo-404",
                )
            ),
        ),
        patch(
            "app.workers.evaluation_worker.publish_leaderboard_event",
            side_effect=capture_pub,
        ),
    ):
        await worker.process_job(
            "test-msg-gh-err",
            {
                "achievement_type": "project",
                "achievement_id": str(proj_id),
                "student_id": str(student_id),
            },
        )

    async with AsyncSessionLocal() as session:
        project = (
            await session.execute(select(Project).where(Project.id == uuid.UUID(proj_id)))
        ).scalar_one_or_none()
        assert project is not None
        assert project.verification_status == VerificationStatus.NEEDS_CLARIFICATION.value
        assert project.score_awarded is None
        assert project.ai_evaluation["status"] == "CRAWL_ERROR"
        assert project.ai_evaluation["crawl_error"]["status_code"] == 404

        clarification = (
            await session.execute(
                select(AchievementClarification).where(
                    AchievementClarification.achievement_id == uuid.UUID(proj_id)
                )
            )
        ).scalar_one_or_none()
        assert clarification is not None
        assert "HTTP 404" in clarification.message

    event_types = [ev[0] for ev in captured_events]
    assert "EVALUATION_STAGE" in event_types
    assert "ACHIEVEMENT_EVALUATED" in event_types
    err_stage = next(
        ev[1]
        for ev in captured_events
        if ev[0] == "EVALUATION_STAGE" and ev[1]["stage"] == "ERROR"
    )
    assert err_stage["error"]["status_code"] == 404


@pytest.mark.asyncio
async def test_evaluation_worker_auto_fills_project_details_from_ai(
    client: AsyncClient,
):
    headers, student_id = await _register_student(client, "worker_autofill")

    # Submit project with ONLY github_url (title derived from slug, no description/tech_stack/live_url)
    proj_res = await client.post(
        "/api/v1/students/me/projects",
        headers=headers,
        json={"github_url": "https://github.com/student/smart-campus-rag"},
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]
    assert proj_res.json()["title"] == "smart-campus-rag"

    from app.core.llm.mock_provider import MockLLMProvider

    crawl_payload = {
        "owner": "student",
        "repo": "smart-campus-rag",
        "branch": "main",
        "file_count": 10,
        "signals": {"has_tests": True, "has_documentation": True, "has_docker": True},
        "sampled_files": ["README.md", "pyproject.toml", "app/main.py"],
        "samples": {
            "README.md": "# Smart Campus RAG\nRetrieval-augmented campus assistant built with FastAPI and pgvector.",
            "pyproject.toml": "[project]\nname='smart-campus-rag'",
            "app/main.py": "from fastapi import FastAPI\napp = FastAPI()",
        },
    }
    ai_payload = {
        "tier": 3,
        "tier_label": "Tier 3: Fullstack MVP",
        "score_awarded": 27.0,
        "confidence_score": 0.93,
        "fraud_flag": False,
        "suggested_title": "Smart Campus RAG Assistant",
        "extracted_description": "Retrieval-augmented campus Q&A backend built with FastAPI, PostgreSQL pgvector, and Docker.",
        "detected_tech_stack": ["Python", "FastAPI", "pgvector", "Docker"],
        "justification": "Inspected README.md, pyproject.toml, and app/main.py.",
        "actionable_tips": ["Add integration tests for vector retrieval."],
    }

    worker = EvaluationWorker(consumer_name="test-worker-autofill", concurrency=1)
    with (
        patch(
            "app.services.evaluators.github_crawler.GitHubCrawler.crawl_repository",
            new=AsyncMock(return_value=crawl_payload),
        ),
        patch(
            "app.services.evaluators.project_evaluator.get_llm_client",
            return_value=MockLLMProvider(ai_payload),
        ),
    ):
        await worker.process_job(
            "test-msg-autofill",
            {
                "achievement_type": "project",
                "achievement_id": str(proj_id),
                "student_id": str(student_id),
            },
        )

    async with AsyncSessionLocal() as session:
        project = (
            await session.execute(select(Project).where(Project.id == uuid.UUID(proj_id)))
        ).scalar_one_or_none()
        assert project is not None
        assert project.verification_status == VerificationStatus.VERIFIED.value
        assert project.title == "Smart Campus RAG Assistant"
        assert "FastAPI" in (project.description or "")
        assert project.tech_stack == ["Python", "FastAPI", "pgvector", "Docker"]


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


@pytest.mark.asyncio
async def test_evaluation_worker_recovers_from_unexpected_evaluator_error(
    client: AsyncClient,
):
    headers, student_id = await _register_student(client, "worker_eval_err")

    proj_res = await client.post(
        "/api/v1/students/me/projects",
        headers=headers,
        json={
            "title": "Failing Eval Repo",
            "description": "Triggers unexpected runtime failure inside evaluator",
            "tech_stack": ["Python"],
            "github_url": "https://github.com/student/eval-error-repo",
        },
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]

    worker = EvaluationWorker(consumer_name="test-worker-eval-err", concurrency=1)
    captured_events = []

    async def capture_pub(event_type: str, data: dict):
        captured_events.append((event_type, data))
        return True

    with (
        patch(
            "app.services.evaluators.project_evaluator.ProjectEvaluator.evaluate",
            new=AsyncMock(side_effect=RuntimeError("Unexpected LLM schema mismatch")),
        ),
        patch(
            "app.workers.evaluation_worker.publish_leaderboard_event",
            side_effect=capture_pub,
        ),
    ):
        await worker.process_job(
            "test-msg-eval-err",
            {
                "achievement_type": "project",
                "achievement_id": str(proj_id),
                "student_id": str(student_id),
            },
        )

    async with AsyncSessionLocal() as session:
        project = (
            await session.execute(select(Project).where(Project.id == uuid.UUID(proj_id)))
        ).scalar_one_or_none()
        assert project is not None
        assert (
            project.verification_status == VerificationStatus.NEEDS_CLARIFICATION.value
        )
        assert project.score_awarded is None
        assert project.ai_evaluation["status"] == "EVALUATION_ERROR"

        clarification = (
            await session.execute(
                select(AchievementClarification).where(
                    AchievementClarification.achievement_id == uuid.UUID(proj_id)
                )
            )
        ).scalar_one_or_none()
        assert clarification is not None
        assert "RuntimeError" in clarification.message

    event_types = [ev[0] for ev in captured_events]
    assert "EVALUATION_STAGE" in event_types
    assert "ACHIEVEMENT_EVALUATED" in event_types
    err_stage = next(
        ev[1]
        for ev in captured_events
        if ev[0] == "EVALUATION_STAGE" and ev[1]["stage"] == "ERROR"
    )
    assert err_stage["error"]["error_type"] == "RuntimeError"
