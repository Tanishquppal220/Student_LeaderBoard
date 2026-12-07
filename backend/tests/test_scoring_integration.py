import io
import uuid
from unittest.mock import AsyncMock, patch

import pymupdf
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.core.llm.mock_provider import MockLLMProvider
from app.models.achievements import (
    AchievementClarification,
    Certification,
    Project,
    VerificationStatus,
)
from app.models.user import StudentProfile
from app.services.scoring import recalculate_student_score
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
            "cgpa": 8.0,
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    profile_res = await client.get("/api/v1/students/me", headers=headers)
    student_id = profile_res.json()["id"]

    # Mark student as verified and initialize baseline score so leaderboard events & Redis ZSETs fire
    async with AsyncSessionLocal() as session:
        stmt = select(StudentProfile).where(StudentProfile.id == uuid.UUID(student_id))
        res = await session.execute(stmt)
        p = res.scalar_one()
        p.is_verified = True
        await session.commit()
        await recalculate_student_score(uuid.UUID(student_id), session)

    return headers, student_id


@pytest.mark.asyncio
async def test_end_to_end_submission_evaluation_scoring_pipeline(client: AsyncClient):
    """
    Full pipeline test:
    1. Student submits project -> Initial state PENDING with no score impact.
    2. EvaluationWorker processes queued job -> Domain evaluator runs.
    3. Auto-approval updates DB -> recalculates composite score -> updates Redis ZSETs.
    4. Both ACHIEVEMENT_EVALUATED and SCORE_UPDATED events broadcast via Pub/Sub.
    """
    headers, student_id = await _register_student(client, "e2e_scoring")

    # 1. Check initial composite score
    init_res = await client.get("/api/v1/students/me", headers=headers)
    assert init_res.status_code == 200
    initial_composite = init_res.json()["composite_score"]
    assert initial_composite > 0.0

    # 2. Submit a technical project
    with patch("app.api.v1.students.enqueue_evaluation_job", new_callable=AsyncMock):
        proj_res = await client.post(
            "/api/v1/students/me/projects",
            headers=headers,
            json={
                "title": "Autonomous Drone Fleet Controller",
                "description": "Distributed ROS2 system with real-time telemetry and Docker Compose",
                "tech_stack": ["Python", "ROS2", "Docker", "FastAPI"],
                "github_url": "https://github.com/student/drone-fleet",
                "demo_url": "https://drone.univ.edu",
            },
        )
    assert proj_res.status_code == 201
    proj_data = proj_res.json()
    proj_id = proj_data["id"]
    assert proj_data["verification_status"] == "PENDING"
    assert proj_data["score_awarded"] is None

    # Verify score hasn't changed before evaluation
    mid_res = await client.get("/api/v1/students/me", headers=headers)
    assert mid_res.json()["composite_score"] == initial_composite

    # 3. Process job with EvaluationWorker
    worker = EvaluationWorker(consumer_name="e2e-worker", concurrency=1)
    job_payload = {
        "achievement_type": "project",
        "achievement_id": str(proj_id),
        "student_id": str(student_id),
    }

    tier4_eval_mock = {
        "tier": 4,
        "score_awarded": 38.0,
        "confidence_score": 0.94,
        "fraud_flag": False,
        "justification": "Production-grade microservice architecture with Docker and telemetry.",
        "actionable_tips": ["Add end-to-end integration tests in CI/CD pipeline."],
    }

    events_captured = []

    async def mock_pub(event_type: str, data: dict):
        events_captured.append({"event": event_type, "data": data})
        return True

    crawl_payload = {
        "owner": "student",
        "repo": "drone-fleet",
        "branch": "main",
        "file_count": 16,
        "signals": {"has_docker": True, "has_tests": True, "has_database": True},
        "sampled_files": ["docker-compose.yml", "app/main.py"],
        "samples": {"app/main.py": "from fastapi import FastAPI\napp = FastAPI()"},
    }

    with (
        patch(
            "app.services.evaluators.github_crawler.GitHubCrawler.crawl_repository",
            new=AsyncMock(return_value=crawl_payload),
        ),
        patch(
            "app.services.evaluators.project_evaluator.get_llm_client",
            return_value=MockLLMProvider(tier4_eval_mock),
        ),
        patch(
            "app.workers.evaluation_worker.publish_leaderboard_event",
            side_effect=mock_pub,
        ),
        patch(
            "app.services.scoring.publish_leaderboard_event",
            side_effect=mock_pub,
        ),
    ):
        await worker.process_job("msg-e2e-1", job_payload)

    # 4. Verify DB updates for Project
    async with AsyncSessionLocal() as session:
        stmt = select(Project).where(Project.id == uuid.UUID(proj_id))
        project = (await session.execute(stmt)).scalar_one_or_none()
        assert project is not None
        assert project.verification_status == VerificationStatus.VERIFIED.value
        assert project.score_awarded == 38.0
        assert project.confidence_score == 0.94
        assert project.verified_at is not None

        # Verify StudentProfile score recalculation
        p_stmt = select(StudentProfile).where(
            StudentProfile.id == uuid.UUID(student_id)
        )
        profile = (await session.execute(p_stmt)).scalar_one_or_none()
        assert profile is not None
        # Saturation K=60: 100*(1 - e^(-38/60)) = 46.92
        # Projects weight = 15%: 46.92 * 0.15 = 7.04 pts
        assert profile.composite_score > initial_composite
        assert profile.composite_score == round(initial_composite + 7.04, 2)

    # 5. Verify WebSocket events captured
    event_names = [e["event"] for e in events_captured]
    assert "SCORE_UPDATED" in event_names
    assert "ACHIEVEMENT_EVALUATED" in event_names

    eval_event = next(
        e for e in events_captured if e["event"] == "ACHIEVEMENT_EVALUATED"
    )
    assert eval_event["data"]["status"] == "VERIFIED"
    assert eval_event["data"]["score_awarded"] == 38.0
    assert eval_event["data"]["tier"] == 4
    assert "telemetry" in eval_event["data"]["justification"]


@pytest.mark.asyncio
async def test_two_way_clarification_withholds_points(client: AsyncClient):
    """
    Verify that an ambiguous submission moves to NEEDS_CLARIFICATION,
    inserts an AchievementClarification dialogue inquiry, and does NOT award score.
    """
    headers, student_id = await _register_student(client, "clarify_e2e")

    init_res = await client.get("/api/v1/students/me", headers=headers)
    initial_composite = init_res.json()["composite_score"]

    # Submit certification
    with patch("app.api.v1.students.enqueue_evaluation_job", new_callable=AsyncMock):
        cert_res = await client.post(
            "/api/v1/students/me/certifications",
            headers=headers,
            json={
                "title": "Cloud Practitioner",
                "issuer": "Coursera",
            },
        )
    assert cert_res.status_code == 201
    cert_id = cert_res.json()["id"]

    worker = EvaluationWorker(consumer_name="clarify-worker", concurrency=1)
    job_payload = {
        "achievement_type": "certification",
        "achievement_id": str(cert_id),
        "student_id": str(student_id),
    }

    clarify_mock = {
        "tier": 3,
        "score_awarded": 18.0,
        "confidence_score": 0.72,
        "fraud_flag": False,
        "justification": "Credential ID is missing and certificate link is ambiguous.",
        "clarification_prompt": "Please provide a verifiable credential URL or upload your certificate PDF.",
    }

    with patch(
        "app.services.evaluators.certificate_evaluator.get_llm_client",
        return_value=MockLLMProvider(clarify_mock),
    ):
        await worker.process_job("msg-clarify-1", job_payload)

    # Verify certification status & dialogue message
    async with AsyncSessionLocal() as session:
        c_stmt = select(Certification).where(Certification.id == uuid.UUID(cert_id))
        cert = (await session.execute(c_stmt)).scalar_one_or_none()
        assert cert.verification_status == VerificationStatus.NEEDS_CLARIFICATION.value
        assert cert.score_awarded is None

        dialogue_stmt = select(AchievementClarification).where(
            AchievementClarification.achievement_id == uuid.UUID(cert_id)
        )
        dialogue = (await session.execute(dialogue_stmt)).scalar_one_or_none()
        assert dialogue is not None
        assert dialogue.sender == "AI_AGENT"
        assert "verifiable credential URL" in dialogue.message

        # Verify composite score remains unchanged
        p_stmt = select(StudentProfile).where(
            StudentProfile.id == uuid.UUID(student_id)
        )
        profile = (await session.execute(p_stmt)).scalar_one_or_none()
        assert profile.composite_score == initial_composite


@pytest.mark.asyncio
async def test_fraud_flag_marks_review_with_zero_points(client: AsyncClient):
    """
    Verify that fraudulent or identity-mismatched submissions are marked
    FLAGGED_FOR_REVIEW with score_awarded = 0.0 and no leaderboard points awarded.
    """
    headers, student_id = await _register_student(client, "fraud_e2e")

    init_res = await client.get("/api/v1/students/me", headers=headers)
    initial_composite = init_res.json()["composite_score"]

    # Submit project
    with patch("app.api.v1.students.enqueue_evaluation_job", new_callable=AsyncMock):
        proj_res = await client.post(
            "/api/v1/students/me/projects",
            headers=headers,
            json={
                "title": "Copied Project",
                "description": "Forked project with identical commits to tutorial",
                "tech_stack": ["JavaScript"],
            },
        )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]

    worker = EvaluationWorker(consumer_name="fraud-worker", concurrency=1)
    job_payload = {
        "achievement_type": "project",
        "achievement_id": str(proj_id),
        "student_id": str(student_id),
    }

    fraud_mock = {
        "tier": 1,
        "score_awarded": 0.0,
        "confidence_score": 0.95,
        "fraud_flag": True,
        "justification": "Fork detected without original author attribution.",
    }

    with patch(
        "app.services.evaluators.project_evaluator.get_llm_client",
        return_value=MockLLMProvider(fraud_mock),
    ):
        await worker.process_job("msg-fraud-1", job_payload)

    async with AsyncSessionLocal() as session:
        p_stmt = select(Project).where(Project.id == uuid.UUID(proj_id))
        proj = (await session.execute(p_stmt)).scalar_one_or_none()
        assert proj.verification_status == VerificationStatus.FLAGGED_FOR_REVIEW.value
        assert proj.score_awarded == 0.0

        p_stmt = select(StudentProfile).where(
            StudentProfile.id == uuid.UUID(student_id)
        )
        profile = (await session.execute(p_stmt)).scalar_one_or_none()
        assert profile.composite_score == initial_composite


@pytest.mark.asyncio
async def test_multi_domain_saturation_integration(client: AsyncClient):
    """
    Verify multi-domain portfolio evaluation:
    Student submits Project (35 pts), Certification (30 pts), and Internship (45 pts).
    All 3 are evaluated, and GET /scoring/breakdown/me reflects accurate saturation curves.
    """
    headers, student_id = await _register_student(client, "multi_domain")

    # 1. Submit Project
    with patch("app.api.v1.students.enqueue_evaluation_job", new_callable=AsyncMock):
        proj_res = await client.post(
            "/api/v1/students/me/projects",
            headers=headers,
            json={"title": "AI Vision Core", "tech_stack": ["OpenCV", "FastAPI"]},
        )
    proj_id = proj_res.json()["id"]

    # 2. Submit Certification
    with patch("app.api.v1.students.enqueue_evaluation_job", new_callable=AsyncMock):
        cert_res = await client.post(
            "/api/v1/students/me/certifications",
            headers=headers,
            json={"title": "AWS Solutions Architect", "issuer": "AWS"},
        )
    cert_id = cert_res.json()["id"]

    # 3. Upload completion certificate PDF & submit paid completion Internship
    pdf_doc = pymupdf.open()
    page = pdf_doc.new_page()
    page.insert_textbox(
        pymupdf.Rect(72, 72, 540, 720),
        (
            "Microsoft Corporation\n"
            "Internship Completion Certificate\n"
            "This certifies that Student multi_domain has successfully completed a "
            "3-month SWE Intern program.\n"
            "Monthly Stipend: INR 50,000\n"
            f"Reference: {student_id}\n"
        ),
        fontsize=12,
    )
    pdf_doc.set_metadata({"creator": "Microsoft HR", "producer": "Microsoft HR"})
    pdf_bytes = pdf_doc.tobytes()
    pdf_doc.close()

    upload_res = await client.post(
        "/api/v1/uploads/document",
        headers=headers,
        files={
            "file": (
                "microsoft_completion.pdf",
                io.BytesIO(pdf_bytes),
                "application/pdf",
            )
        },
    )
    assert upload_res.status_code == 201
    upload_data = upload_res.json()

    with patch("app.api.v1.students.enqueue_evaluation_job", new_callable=AsyncMock):
        intern_res = await client.post(
            "/api/v1/students/me/internships",
            headers=headers,
            json={
                "company": "Microsoft",
                "role": "SWE Intern",
                "duration_months": 3,
                "proof_stage": "completion_certificate",
                "stipend_monthly": 50000.0,
                "document_path": upload_data["document_path"],
                "document_hash": upload_data["document_hash"],
                "document_mime_type": upload_data["mime_type"],
            },
        )
    assert intern_res.status_code == 201
    intern_id = intern_res.json()["id"]

    # Process all three jobs
    worker = EvaluationWorker(consumer_name="multi-worker", concurrency=1)

    eval_mocks = {
        "project": {
            "tier": 4,
            "score_awarded": 35.0,
            "confidence_score": 0.92,
            "fraud_flag": False,
            "justification": "Production project.",
            "actionable_tips": [],
        },
        "certification": {
            "tier": 1,
            "score_awarded": 30.0,
            "confidence_score": 0.95,
            "fraud_flag": False,
            "justification": "Verified AWS certification.",
            "actionable_tips": [],
        },
        "internship": {
            "tier": 1,
            "score_awarded": 45.0,
            "confidence_score": 0.94,
            "fraud_flag": False,
            "student_name": "Student multi_domain",
            "company_name": "Microsoft",
            "duration_months": 3,
            "stipend_monthly": 50000.0,
            "detected_proof_stage": "completion_certificate",
            "is_official_letterhead": True,
            "justification": "Tier 1 Enterprise internship.",
            "actionable_tips": [],
        },
    }

    with (
        patch(
            "app.services.evaluators.project_evaluator.get_llm_client",
            return_value=MockLLMProvider(eval_mocks["project"]),
        ),
        patch(
            "app.services.evaluators.certificate_evaluator.get_llm_client",
            return_value=MockLLMProvider(eval_mocks["certification"]),
        ),
        patch(
            "app.services.evaluators.internship_evaluator.get_llm_client",
            return_value=MockLLMProvider(eval_mocks["internship"]),
        ),
    ):
        await worker.process_job(
            "msg-p",
            {
                "achievement_type": "project",
                "achievement_id": proj_id,
                "student_id": student_id,
            },
        )
        await worker.process_job(
            "msg-c",
            {
                "achievement_type": "certification",
                "achievement_id": cert_id,
                "student_id": student_id,
            },
        )
        await worker.process_job(
            "msg-i",
            {
                "achievement_type": "internship",
                "achievement_id": intern_id,
                "student_id": student_id,
            },
        )

    # Inspect GET /api/v1/scoring/breakdown/me
    bd_res = await client.get("/api/v1/scoring/breakdown/me", headers=headers)
    assert bd_res.status_code == 200
    bd = bd_res.json()
    dims = bd["dimensions"]

    # Projects (K=60): 100 * (1 - e^(-35/60)) = 44.2
    assert dims["projects"]["normalized"] == 44.2

    # Certifications (K=50): 100 * (1 - e^(-30/50)) = 45.12
    assert dims["certifications"]["normalized"] == 45.12

    # Internships (K=60): 100 * (1 - e^(-45/60)) = 52.76
    assert dims["internships"]["normalized"] == 52.76

    # Verify composite score is greater than zero and breakdown adds up
    assert bd["composite_score"] > 0.0
    sum_pts = sum(d["points_earned"] for d in dims.values())
    assert abs(sum_pts - bd["composite_score"]) < 0.1
