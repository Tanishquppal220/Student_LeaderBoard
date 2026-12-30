import asyncio
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.api.v1.students import _enqueue_or_record_failure
from app.core.config import Settings
from app.core.database import AsyncSessionLocal
from app.core.llm.base import LLMProviderError
from app.core.llm.bedrock_provider import BedrockLLMProvider
from app.core.llm.openai_provider import OpenAICompatibleProvider
from app.core.redis import (
    enqueue_evaluation_job,
    get_redis,
    init_evaluation_stream,
    read_evaluation_stream_batch,
    reclaim_stale_evaluation_jobs,
)
from app.core.security import create_access_token, get_password_hash
from app.models.achievements import (
    AchievementClarification,
    Project,
    VerificationStatus,
)
from app.models.user import StudentProfile, User, UserRole
from app.services.evaluators.base import EvaluationResult, read_document_bytes
from app.services.nlp.document_forensics import analyze_document_forensics
from app.workers.evaluation_worker import EvaluationWorker


@pytest.mark.asyncio
async def test_bedrock_and_openai_providers_fail_loudly_without_mock_fallback():
    bedrock = BedrockLLMProvider()
    with (
        patch("app.core.llm.bedrock_provider.settings.AWS_ACCESS_KEY_ID", ""),
        patch("app.core.llm.bedrock_provider.settings.AWS_SECRET_ACCESS_KEY", ""),
    ):
        with pytest.raises(LLMProviderError) as exc_info:
            await bedrock.generate_json("grade this repo")
        assert exc_info.value.provider == "bedrock"
        assert exc_info.value.error_type == "not_configured"

    openai = OpenAICompatibleProvider()
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = False
    mock_client.post.side_effect = RuntimeError("Connection refused")

    with patch("app.core.llm.openai_provider.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(LLMProviderError) as oai_exc:
            await openai.generate_json("grade this repo")
        assert "Connection refused" in oai_exc.value.message


@pytest.mark.asyncio
async def test_worker_moves_llm_failure_to_failed_queue_and_admin_can_replay(
    client: AsyncClient,
):
    suffix = uuid.uuid4().hex[:6]
    email = f"llm_fail.{suffix}@univ.edu"
    password = "Password123!"
    reg_num = f"2026{int(uuid.uuid4().int % 1000000):06d}"

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "LLM Fail Student",
            "registration_number": reg_num,
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    stu_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
    profile_res = await client.get("/api/v1/students/me", headers=stu_headers)
    student_id = profile_res.json()["id"]

    proj_res = await client.post(
        "/api/v1/students/me/projects",
        headers=stu_headers,
        json={"title": "LLM Outage Test Project", "tech_stack": ["Python"]},
    )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]

    # Create admin auth token
    admin_id = uuid.uuid4()
    async with AsyncSessionLocal() as session:
        session.add(
            User(
                id=admin_id,
                email=f"admin.replay.{suffix}@univ.edu",
                password_hash=get_password_hash("AdminPass123!"),
                role=UserRole.ADMIN,
            )
        )
        await session.commit()
    admin_headers = {
        "Authorization": f"Bearer {create_access_token({'sub': str(admin_id), 'role': 'admin'})}"
    }

    # Clear failed stream before test
    redis_client = await get_redis()
    await redis_client.delete("stream:evaluations:failed")

    worker = EvaluationWorker(consumer_name="test-llm-fail", concurrency=1)
    with patch(
        "app.services.evaluators.project_evaluator.ProjectEvaluator.evaluate",
        new=AsyncMock(
            side_effect=LLMProviderError(
                "Bedrock throttled",
                provider="bedrock",
                model="claude-haiku",
                status_code=429,
                error_type="ThrottlingException",
            )
        ),
    ):
        await worker.process_job(
            "msg-llm-fail",
            {
                "achievement_type": "project",
                "achievement_id": str(proj_id),
                "student_id": str(student_id),
            },
        )

    async with AsyncSessionLocal() as session:
        proj = (
            await session.execute(select(Project).where(Project.id == uuid.UUID(proj_id)))
        ).scalar_one()
        assert proj.verification_status == VerificationStatus.PENDING.value
        assert proj.score_awarded is None
        assert proj.ai_evaluation["status"] == "LLM_FAILED"
        assert proj.ai_evaluation["error"]["provider"] == "bedrock"
        clar = (
            await session.execute(
                select(AchievementClarification).where(
                    AchievementClarification.achievement_id == uuid.UUID(proj_id)
                )
            )
        ).scalar_one_or_none()
        assert clar is None

    failed_res = await client.get("/api/v1/admin/evaluations/failed", headers=admin_headers)
    assert failed_res.status_code == 200
    assert any(item["achievement_id"] == proj_id for item in failed_res.json()["items"])

    retry_res = await client.post(
        "/api/v1/admin/evaluations/retry-failed", headers=admin_headers
    )
    assert retry_res.status_code == 200
    assert retry_res.json()["requeued_count"] >= 1


@pytest.mark.asyncio
async def test_fraud_flag_always_routes_to_flagged_for_review(client: AsyncClient):
    suffix = uuid.uuid4().hex[:6]
    email = f"fraud_route.{suffix}@univ.edu"
    password = "Password123!"
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "Fraud Route Student",
            "registration_number": f"2026{int(uuid.uuid4().int % 1000000):06d}",
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
    student_id = (await client.get("/api/v1/students/me", headers=headers)).json()["id"]
    proj_id = (
        await client.post(
            "/api/v1/students/me/projects",
            headers=headers,
            json={"title": "Fraud Project", "tech_stack": ["Python"]},
        )
    ).json()["id"]

    fraud_result = EvaluationResult(
        tier=1,
        tier_label="Fraud",
        score_awarded=30.0,
        confidence_score=0.72,
        fraud_flag=True,
        justification="Tampered proof.",
        clarification_prompt="Even with a prompt, fraud must flag.",
    )
    worker = EvaluationWorker(consumer_name="test-fraud-route", concurrency=1)
    with patch(
        "app.services.evaluators.project_evaluator.ProjectEvaluator.evaluate",
        new=AsyncMock(return_value=fraud_result),
    ):
        await worker.process_job(
            "msg-fraud",
            {
                "achievement_type": "project",
                "achievement_id": str(proj_id),
                "student_id": str(student_id),
            },
        )

    async with AsyncSessionLocal() as session:
        proj = (
            await session.execute(select(Project).where(Project.id == uuid.UUID(proj_id)))
        ).scalar_one()
        assert proj.verification_status == VerificationStatus.FLAGGED_FOR_REVIEW.value
        assert proj.score_awarded == 0.0


def test_read_document_bytes_blocks_path_traversal_and_cross_tenant(tmp_path):
    from app.core.config import settings

    student_a = uuid.uuid4()
    student_b = uuid.uuid4()
    dir_b = tmp_path / str(student_b)
    dir_b.mkdir()
    secret_file = dir_b / "proof.pdf"
    secret_file.write_bytes(b"SECRET_B")

    with patch.object(settings, "UPLOAD_DIR", tmp_path):
        assert read_document_bytes(f"../{student_b}/proof.pdf", b"", student_id=student_a) == b""
        assert read_document_bytes("/etc/passwd", b"", student_id=student_a) == b""
        assert read_document_bytes(f"{student_b}/proof.pdf", b"", student_id=student_b) == b"SECRET_B"


@pytest.mark.asyncio
async def test_submit_certification_rejects_cross_tenant_document_path(client: AsyncClient):
    suffix = uuid.uuid4().hex[:6]
    email = f"path_check.{suffix}@univ.edu"
    password = "Password123!"
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "Path Check",
            "registration_number": f"2026{int(uuid.uuid4().int % 1000000):06d}",
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
    res = await client.post(
        "/api/v1/students/me/certifications",
        headers=headers,
        json={
            "title": "AWS",
            "issuer": "Amazon",
            "document_path": "../../.env",
        },
    )
    assert res.status_code == 400


def test_forensics_parse_crash_returns_moderate_risk():
    with patch(
        "app.services.nlp.document_forensics._analyze_pdf_forensics",
        side_effect=RuntimeError("corrupt xref"),
    ):
        report = analyze_document_forensics(
            b"%PDF-corrupt", mime_type="application/pdf", force_run=True
        )
        assert report.tamper_risk_score >= 0.40
        assert "forensic_parse_error" in report.forensic_flags


def test_production_settings_validation_rejects_insecure_defaults():
    insecure = Settings(ENVIRONMENT="production", SECRET_KEY="short")
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        insecure.validate_production_settings()

    mock_llm = Settings(
        ENVIRONMENT="production",
        SECRET_KEY="x" * 40,
        LLM_PROVIDER="mock",
    )
    with pytest.raises(RuntimeError, match="LLM_PROVIDER"):
        mock_llm.validate_production_settings()

    valid = Settings(
        ENVIRONMENT="production",
        SECRET_KEY="x" * 40,
        LLM_PROVIDER="bedrock",
        NLP_BACKEND="local",
        ALLOWED_ORIGINS=["https://leaderboard.example.com"],
    )
    valid.validate_production_settings()


@pytest.mark.asyncio
async def test_rank_me_uses_requested_dimension_for_cohort_rank(client: AsyncClient):
    suffix = uuid.uuid4().hex[:6]
    branch = f"TestBranch-{suffix}"

    async def make_student(
        name_tag: str,
        cgpa: float,
        gh_score: float,
        comp_score: float,
        lc_score: float | None = None,
    ):
        em = f"{name_tag}.{suffix}@univ.edu"
        pw = "Password123!"
        reg = f"2026{int(uuid.uuid4().int % 1000000):06d}"
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": em,
                "password": pw,
                "name": name_tag,
                "registration_number": reg,
                "program": "BTech",
                "branch": branch,
                "batch": 2026,
                "cgpa": cgpa,
            },
        )
        tok = (
            await client.post("/api/v1/auth/login", json={"email": em, "password": pw})
        ).json()["access_token"]
        hdrs = {"Authorization": f"Bearer {tok}"}
        sid = uuid.UUID((await client.get("/api/v1/students/me", headers=hdrs)).json()["id"])
        async with AsyncSessionLocal() as session:
            prof = (
                await session.execute(select(StudentProfile).where(StudentProfile.id == sid))
            ).scalar_one()
            prof.is_verified = True
            prof.github_score = gh_score
            prof.leetcode_score = gh_score if lc_score is None else lc_score
            prof.composite_score = comp_score
            await session.commit()
        return hdrs

    # Student A has LOWER composite score, but HIGHER coding score (avg 50.145 -> rounds to 50.14)
    hdrs_a = await make_student(
        "codetop", cgpa=6.0, gh_score=50.15, lc_score=50.14, comp_score=40.0
    )
    await make_student("comphigh", cgpa=9.5, gh_score=20.0, comp_score=80.0)

    rank_res = await client.get(
        "/api/v1/leaderboard/rank/me?dimension=coding", headers=hdrs_a
    )
    assert rank_res.status_code == 200
    data = rank_res.json()
    assert data["cohort_rank"] == 1
    assert data["points_to_next"] is None
    assert data["dimension_score"] == 50.14


@pytest.mark.asyncio
async def test_enqueue_failure_resets_processing_status_to_pending():
    proj = Project(
        student_id=uuid.uuid4(),
        title="Redis Outage Project",
        verification_status=VerificationStatus.PROCESSING.value,
    )
    mock_db = AsyncMock()
    with patch(
        "app.api.v1.students.enqueue_evaluation_job",
        new=AsyncMock(return_value=""),
    ):
        await _enqueue_or_record_failure(
            proj,
            {"achievement_type": "project", "achievement_id": str(uuid.uuid4())},
            mock_db,
        )
    assert proj.verification_status == VerificationStatus.PENDING.value
    assert proj.ai_evaluation["status"] == "QUEUE_ERROR"
    mock_db.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_worker_cancellation_leaves_job_unacked_and_xautoclaim_reclaims_it():
    suffix = uuid.uuid4().hex[:8]
    stream_key = f"stream:test-reclaim:{suffix}"
    group_name = f"group-{suffix}"
    job = {
        "achievement_type": "project",
        "achievement_id": str(uuid.uuid4()),
        "student_id": str(uuid.uuid4()),
    }

    redis_client = await get_redis()
    try:
        await init_evaluation_stream(stream_key=stream_key, group_name=group_name)
        msg_id = await enqueue_evaluation_job(job, stream_key=stream_key)
        assert msg_id

        # Dead consumer reads job without ACKing
        batch = await read_evaluation_stream_batch(
            consumer_name="dead-worker",
            count=1,
            block_ms=50,
            stream_key=stream_key,
            group_name=group_name,
        )
        assert len(batch) == 1
        await asyncio.sleep(0.05)

        reclaimed = await reclaim_stale_evaluation_jobs(
            consumer_name="recovered-worker",
            min_idle_ms=10,
            stream_key=stream_key,
            group_name=group_name,
        )
        assert len(reclaimed) == 1
        assert reclaimed[0][0] == msg_id
        assert reclaimed[0][1]["achievement_id"] == job["achievement_id"]
    finally:
        await redis_client.delete(stream_key)

    # Worker cancellation must not XACK an unfinished job, and duplicate msg_id dispatch is skipped
    worker = EvaluationWorker(consumer_name="cancel-worker", concurrency=2)
    started = asyncio.Event()

    async def slow_job(mid, payload):
        started.set()
        await asyncio.sleep(10)

    ack_mock = AsyncMock()
    with (
        patch.object(worker, "process_job", side_effect=slow_job),
        patch("app.workers.evaluation_worker.ack_evaluation_job", new=ack_mock),
    ):
        worker._dispatch_jobs([("1700-0", job), ("1700-0", job)])
        assert len(worker._active_tasks) == 1
        assert "1700-0" in worker._in_flight_msg_ids
        await started.wait()

        task = next(iter(worker._active_tasks))
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

        ack_mock.assert_not_awaited()
        assert "1700-0" not in worker._in_flight_msg_ids


@pytest.mark.asyncio
async def test_admin_replay_recovers_queue_error_achievements(client: AsyncClient):
    suffix = uuid.uuid4().hex[:6]
    email = f"queue_err.{suffix}@univ.edu"
    password = "Password123!"
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "Queue Error Student",
            "registration_number": f"2026{int(uuid.uuid4().int % 1000000):06d}",
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
        },
    )
    tok = (
        await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    ).json()["access_token"]
    stu_headers = {"Authorization": f"Bearer {tok}"}

    with patch(
        "app.api.v1.students.enqueue_evaluation_job",
        new=AsyncMock(return_value=""),
    ):
        proj_res = await client.post(
            "/api/v1/students/me/projects",
            headers=stu_headers,
            json={"title": "Stranded Queue Project", "tech_stack": ["Python"]},
        )
    assert proj_res.status_code == 201
    proj_id = proj_res.json()["id"]
    assert proj_res.json()["ai_evaluation"]["status"] == "QUEUE_ERROR"

    admin_id = uuid.uuid4()
    async with AsyncSessionLocal() as session:
        session.add(
            User(
                id=admin_id,
                email=f"admin.qerr.{suffix}@univ.edu",
                password_hash=get_password_hash("AdminPass123!"),
                role=UserRole.ADMIN,
            )
        )
        await session.commit()
    admin_headers = {
        "Authorization": f"Bearer {create_access_token({'sub': str(admin_id), 'role': 'admin'})}"
    }

    failed_res = await client.get("/api/v1/admin/evaluations/failed", headers=admin_headers)
    assert failed_res.status_code == 200
    assert any(item["achievement_id"] == proj_id for item in failed_res.json()["items"])

    retry_res = await client.post(
        "/api/v1/admin/evaluations/retry-failed", headers=admin_headers
    )
    assert retry_res.status_code == 200
    assert any(item["achievement_id"] == proj_id for item in retry_res.json()["items"])

    async with AsyncSessionLocal() as session:
        proj = (
            await session.execute(select(Project).where(Project.id == uuid.UUID(proj_id)))
        ).scalar_one()
        assert proj.ai_evaluation["status"] == "REQUEUED_BY_ADMIN"


@pytest.mark.asyncio
async def test_hackathon_placeholder_name_not_flagged_as_fraud():
    from types import SimpleNamespace

    from app.services.evaluators.hackathon_evaluator import HackathonEvaluator

    mock_client = AsyncMock()
    mock_client.generate_json = AsyncMock(
        return_value={
            "student_name": "N/A",
            "tier": 2,
            "score_awarded": 32.0,
            "confidence_score": 0.90,
            "fraud_flag": False,
            "is_tampered_or_edited": False,
            "justification": "Verified inter-collegiate finalist.",
        }
    )
    hack = SimpleNamespace(
        id=uuid.uuid4(),
        name="HackMIT Regional",
        organizer="MIT",
        year=2026,
        position="Finalist",
        prize_amount=None,
        document_path=None,
        document_mime_type=None,
    )
    profile = SimpleNamespace(id=uuid.uuid4(), name="Aarav Sharma")
    with patch(
        "app.services.evaluators.hackathon_evaluator.get_llm_client",
        return_value=mock_client,
    ):
        res = await HackathonEvaluator().evaluate(hack, profile)
    assert res.fraud_flag is False
    assert res.score_awarded == 32.0
