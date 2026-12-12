import io
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.api.deps import require_student
from app.api.v1.admin import _extract_achievement_title_and_details
from app.core.config import settings
from app.core.database import get_db
from app.main import app
from app.models.achievements import VerificationStatus
from app.schemas.achievements import DocumentUploadResponse, InternshipProofUpdate
from app.services.nlp.document_extractor import ExtractedDocument
from app.services.nlp.document_forensics import ForensicReport


def _make_scalar_result(value):
    res = MagicMock()
    res.scalar_one_or_none.return_value = value
    return res


def _make_scalars_all_result(items):
    res = MagicMock()
    scalars = MagicMock()
    scalars.all.return_value = items
    res.scalars.return_value = scalars
    return res


def _make_rows_result(rows):
    res = MagicMock()
    res.all.return_value = rows
    return res


def _make_internship_record(
    *,
    internship_id: uuid.UUID | None = None,
    student_id: uuid.UUID | None = None,
    company: str = "Google",
    role: str = "SWE Intern",
    entry_type: str = "internship",
    proof_stage: str = "offer_letter",
    start_date: date | None = date(2026, 5, 1),
    end_date: date | None = date(2026, 7, 31),
    duration_months: int = 3,
    stipend_monthly: float | None = 0.0,
    ctc_annual: float | None = None,
    work_summary: str | None = None,
    verification_status: str = VerificationStatus.NEEDS_CLARIFICATION.value,
    document_path: str | None = "s1/offer.pdf",
    document_hash: str | None = "a" * 64,
    document_mime_type: str | None = "application/pdf",
    lor_document_path: str | None = None,
    lor_document_hash: str | None = None,
    lor_document_mime_type: str | None = None,
):
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id=internship_id or uuid.uuid4(),
        student_id=student_id or uuid.uuid4(),
        company=company,
        role=role,
        entry_type=entry_type,
        proof_stage=proof_stage,
        start_date=start_date,
        end_date=end_date,
        duration_months=duration_months,
        stipend_monthly=stipend_monthly,
        ctc_annual=ctc_annual,
        work_summary=work_summary,
        verification_status=verification_status,
        score_awarded=None,
        confidence_score=None,
        ai_evaluation=None,
        verified_at=None,
        verified_by=None,
        document_path=document_path,
        document_hash=document_hash,
        document_mime_type=document_mime_type,
        lor_document_path=lor_document_path,
        lor_document_hash=lor_document_hash,
        lor_document_mime_type=lor_document_mime_type,
        created_at=now,
        updated_at=now,
    )


def test_document_upload_response_backward_compatibility():
    """DocumentUploadResponse preserves legacy defaults and accepts forensic fields."""
    legacy = DocumentUploadResponse(
        document_path="student/file.pdf",
        document_hash="b" * 64,
        mime_type="application/pdf",
        file_name="file.pdf",
        size_bytes=1234,
    )
    assert legacy.tamper_risk_score is None
    assert legacy.forensic_flags == []
    assert legacy.extracted_urls == []

    enriched = DocumentUploadResponse(
        document_path="student/file.pdf",
        document_hash="b" * 64,
        mime_type="application/pdf",
        file_name="file.pdf",
        size_bytes=1234,
        tamper_risk_score=0.45,
        forensic_flags=["suspicious_pdf_editor:canva"],
        extracted_urls=["https://verify.example.com/cert/1"],
    )
    assert enriched.tamper_risk_score == 0.45
    assert enriched.forensic_flags == ["suspicious_pdf_editor:canva"]
    assert enriched.extracted_urls == ["https://verify.example.com/cert/1"]


def test_internship_proof_update_schema_validation():
    """InternshipProofUpdate validates optional fields, sanitizes text, and checks dates."""
    upd = InternshipProofUpdate(
        proof_stage="completion_certificate",
        work_summary="  Implemented distributed caching layer.  ",
        lor_document_path="  student/lor.pdf  ",
        lor_document_hash="c" * 64,
        lor_document_mime_type="application/pdf",
        start_date=date(2026, 5, 1),
        end_date=date(2026, 7, 31),
        stipend_monthly=25000.0,
        ctc_annual=1800000.0,
    )
    assert upd.work_summary == "Implemented distributed caching layer."
    assert upd.lor_document_path == "student/lor.pdf"

    blank = InternshipProofUpdate(work_summary="   ")
    assert blank.work_summary is None

    with pytest.raises(ValidationError):
        InternshipProofUpdate(
            start_date=date(2026, 8, 1),
            end_date=date(2026, 7, 1),
        )

    with pytest.raises(ValidationError):
        InternshipProofUpdate(proof_stage="invalid_stage")

    with pytest.raises(ValidationError):
        InternshipProofUpdate(stipend_monthly=-100.0)


@pytest.mark.asyncio
async def test_upload_document_attaches_forensics_and_blocks_near_duplicates(tmp_path: Path):
    """Upload endpoint runs OCR + forensics, blocks >=0.88 cross-student near-dupes, and saves valid files."""
    student_id = uuid.uuid4()
    mock_profile = SimpleNamespace(id=student_id)
    mock_db = MagicMock()
    mock_db.execute = AsyncMock()

    app.dependency_overrides[require_student] = lambda: mock_profile
    app.dependency_overrides[get_db] = lambda: mock_db

    substantial_text = (
        "Certificate of Completion. This is to certify that Aarav Sharma has successfully "
        "completed the Cloud Native Engineering Internship at Acme Robotics Private Limited "
        "from May 2026 to July 2026 covering distributed systems and backend APIs. ID: 0192."
    )
    distinct_text = (
        "Official Cloud Native Computing Foundation Kubernetes Administrator Certification "
        "awarded for passing practical cluster administration examination in 2026."
    )

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            with patch.object(settings, "UPLOAD_DIR", tmp_path):
                # 1. Cross-student SHA-256 duplicate returns 409 immediately
                mock_db.execute.side_effect = [_make_scalar_result(uuid.uuid4())]
                sha_res = await ac.post(
                    "/api/v1/uploads/document",
                    files={"file": ("dup.pdf", io.BytesIO(b"%PDF-same-bytes"), "application/pdf")},
                )
                assert sha_res.status_code == 409
                assert "duplicate document detected" in sha_res.json()["detail"].lower()

                # 2. Cross-student near-duplicate (>= 0.88) via another student's ai_evaluation text returns 409
                other_cert = SimpleNamespace(
                    id=uuid.uuid4(),
                    title="Acme Internship",
                    ai_evaluation={
                        "extracted_metadata": {
                            "ocr_text_preview": (
                                "Certificate of Completion. This is to certify that Aarav Sharma has successfully "
                                "completed the Cloud Native Engineering Internship at Acme Robotics Private Limited "
                                "from May 2026 to July 2026 covering distributed systems and backend APIs. ID: 0193."
                            )
                        }
                    },
                )
                mock_db.execute.side_effect = [
                    _make_scalar_result(None),  # Certification SHA
                    _make_scalar_result(None),  # Hackathon SHA
                    _make_scalar_result(None),  # Internship SHA
                    _make_rows_result([(other_cert.id, other_cert.ai_evaluation, other_cert.title)]),  # Certification corpus
                    _make_rows_result([]),  # Hackathon corpus
                    _make_rows_result([]),  # Internship corpus
                ]
                with patch(
                    "app.api.v1.uploads.extract_document_content_async",
                    new=AsyncMock(
                        return_value=ExtractedDocument(
                            text=substantial_text,
                            method="pymupdf_native",
                            confidence=1.0,
                        )
                    ),
                ):
                    near_res = await ac.post(
                        "/api/v1/uploads/document",
                        files={"file": ("near.pdf", io.BytesIO(b"%PDF-near-dup"), "application/pdf")},
                    )
                assert near_res.status_code == 409
                assert "similar proof content" in near_res.json()["detail"].lower()
                # Rejected duplicate must not be persisted to disk
                assert not (tmp_path / str(student_id)).exists()

                # 3. Distinct substantial document passes and returns forensic metadata
                mock_db.execute.side_effect = [
                    _make_scalar_result(None),
                    _make_scalar_result(None),
                    _make_scalar_result(None),
                    _make_rows_result([(other_cert.id, other_cert.ai_evaluation, other_cert.title)]),
                    _make_rows_result([]),
                    _make_rows_result([]),
                ]
                forensic_stub = ForensicReport(
                    tamper_risk_score=0.42,
                    forensic_flags=["pdf_post_issuance_edit"],
                    extracted_urls=["https://verify.cncf.io/cert-99"],
                )
                with (
                    patch(
                        "app.api.v1.uploads.extract_document_content_async",
                        new=AsyncMock(
                            return_value=ExtractedDocument(
                                text=distinct_text,
                                method="pymupdf_native",
                                confidence=0.98,
                            )
                        ),
                    ),
                    patch(
                        "app.api.v1.uploads.analyze_document_forensics_async",
                        new=AsyncMock(return_value=forensic_stub),
                    ),
                ):
                    ok_res = await ac.post(
                        "/api/v1/uploads/document",
                        files={"file": ("ckad.pdf", io.BytesIO(b"%PDF-distinct-doc"), "application/pdf")},
                    )
                assert ok_res.status_code == 201
                body = ok_res.json()
                assert body["tamper_risk_score"] == 0.42
                assert body["forensic_flags"] == ["pdf_post_issuance_edit"]
                assert body["extracted_urls"] == ["https://verify.cncf.io/cert-99"]
                assert (tmp_path / body["document_path"]).is_file()

                # 4. Short extracted text (< 60 chars) skips near-duplicate corpus scan
                mock_db.execute.side_effect = [
                    _make_scalar_result(None),
                    _make_scalar_result(None),
                    _make_scalar_result(None),
                ]
                with (
                    patch(
                        "app.api.v1.uploads.extract_document_content_async",
                        new=AsyncMock(
                            return_value=ExtractedDocument(
                                text="Short OCR text",
                                method="mock",
                                confidence=1.0,
                            )
                        ),
                    ),
                    patch(
                        "app.api.v1.uploads.analyze_document_forensics_async",
                        new=AsyncMock(
                            return_value=ForensicReport(
                                tamper_risk_score=0.05,
                                forensic_flags=[],
                                extracted_urls=[],
                            )
                        ),
                    ),
                ):
                    short_res = await ac.post(
                        "/api/v1/uploads/document",
                        files={"file": ("short.pdf", io.BytesIO(b"%PDF-short"), "application/pdf")},
                    )
                assert short_res.status_code == 201
                assert mock_db.execute.call_count >= 3

                # 5. Cross-student near-duplicate against another student's Internship.work_summary returns 409
                other_intern = SimpleNamespace(
                    id=uuid.uuid4(),
                    work_summary=substantial_text,
                    ai_evaluation=None,
                )
                mock_db.execute.side_effect = [
                    _make_scalar_result(None),
                    _make_scalar_result(None),
                    _make_scalar_result(None),
                    _make_rows_result([]),
                    _make_rows_result([]),
                    _make_rows_result([(other_intern.id, other_intern.ai_evaluation, other_intern.work_summary)]),
                ]
                with patch(
                    "app.api.v1.uploads.extract_document_content_async",
                    new=AsyncMock(
                        return_value=ExtractedDocument(
                            text=substantial_text,
                            method="pymupdf_native",
                            confidence=1.0,
                        )
                    ),
                ):
                    intern_dup_res = await ac.post(
                        "/api/v1/uploads/document",
                        files={"file": ("intern_dup.pdf", io.BytesIO(b"%PDF-intern-dup"), "application/pdf")},
                    )
                assert intern_dup_res.status_code == 409

                # 6. Cross-student near-duplicate against Hackathon.ai_evaluation.extracted_text returns 409
                other_hack = SimpleNamespace(
                    id=uuid.uuid4(),
                    name="National Hackathon",
                    ai_evaluation={"extracted_text": substantial_text},
                )
                mock_db.execute.side_effect = [
                    _make_scalar_result(None),
                    _make_scalar_result(None),
                    _make_scalar_result(None),
                    _make_rows_result([]),
                    _make_rows_result([(other_hack.id, other_hack.ai_evaluation, other_hack.name)]),
                    _make_rows_result([]),
                ]
                with patch(
                    "app.api.v1.uploads.extract_document_content_async",
                    new=AsyncMock(
                        return_value=ExtractedDocument(
                            text=substantial_text,
                            method="pymupdf_native",
                            confidence=1.0,
                        )
                    ),
                ):
                    hack_dup_res = await ac.post(
                        "/api/v1/uploads/document",
                        files={"file": ("hack_dup.pdf", io.BytesIO(b"%PDF-hack-dup"), "application/pdf")},
                    )
                assert hack_dup_res.status_code == 409
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_add_internship_duplicate_and_overlap_checks():
    """add_internship blocks same-company overlapping dates or undated same-role entries with 409."""
    student_id = uuid.uuid4()
    mock_profile = SimpleNamespace(id=student_id)
    mock_db = MagicMock()
    mock_db.execute = AsyncMock()
    mock_db.add = MagicMock()
    mock_db.commit = AsyncMock()

    async def _refresh(obj):
        now = datetime.now(timezone.utc)
        obj.id = uuid.uuid4()
        obj.created_at = now
        obj.updated_at = now
        obj.verification_status = VerificationStatus.PENDING.value
        obj.score_awarded = None
        obj.confidence_score = None
        obj.ai_evaluation = None
        obj.verified_at = None
        obj.verified_by = None

    mock_db.refresh = AsyncMock(side_effect=_refresh)

    app.dependency_overrides[require_student] = lambda: mock_profile
    app.dependency_overrides[get_db] = lambda: mock_db

    existing_dated = _make_internship_record(
        student_id=student_id,
        company="  Google LLC ",
        role="SWE Intern",
        start_date=date(2026, 5, 1),
        end_date=date(2026, 7, 31),
    )
    existing_undated = _make_internship_record(
        student_id=student_id,
        company="Microsoft Corp.",
        role="SWE Intern",
        start_date=None,
        end_date=None,
    )

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            with (
                patch(
                    "app.api.v1.students.enqueue_evaluation_job",
                    new=AsyncMock(),
                ) as mock_enqueue,
                patch(
                    "app.api.v1.students.recalculate_student_score",
                    new=AsyncMock(),
                ) as mock_recalc,
            ):
                # 1. Overlapping dates at normalized same company -> 409 (even with slightly different role)
                mock_db.execute.return_value = _make_scalars_all_result([existing_dated])
                overlap_res = await ac.post(
                    "/api/v1/students/me/internships",
                    json={
                        "company": "google",
                        "role": "Software Engineering Intern",
                        "proof_stage": "completion_certificate",
                        "start_date": "2026-05-15",
                        "end_date": "2026-08-01",
                        "duration_months": 3,
                    },
                )
                assert overlap_res.status_code == 409
                assert "overlapping or duplicate internship" in overlap_res.json()["detail"].lower()

                # 2. Non-overlapping dates at same company -> 201
                mock_db.execute.return_value = _make_scalars_all_result([existing_dated])
                non_overlap_res = await ac.post(
                    "/api/v1/students/me/internships",
                    json={
                        "company": "Google",
                        "role": "STEP Intern",
                        "start_date": "2025-05-01",
                        "end_date": "2025-07-31",
                        "duration_months": 3,
                    },
                )
                assert non_overlap_res.status_code == 201
                assert mock_enqueue.await_count == 1
                assert mock_recalc.await_count == 1

                # 3. Missing dates + matching normalized company & role -> 409
                mock_db.execute.return_value = _make_scalars_all_result([existing_undated])
                undated_dup_res = await ac.post(
                    "/api/v1/students/me/internships",
                    json={
                        "company": "microsoft",
                        "role": "  swe   intern ",
                        "proof_stage": "completion_certificate",
                        "duration_months": 3,
                    },
                )
                assert undated_dup_res.status_code == 409

                # 4. Missing dates + same company + distinct role -> 201
                mock_db.execute.return_value = _make_scalars_all_result([existing_undated])
                undated_other_res = await ac.post(
                    "/api/v1/students/me/internships",
                    json={
                        "company": "Microsoft",
                        "role": "PM Intern",
                        "duration_months": 3,
                    },
                )
                assert undated_other_res.status_code == 201

                # 5. Start-date-only entry overlapping an existing dated internship -> 409
                mock_db.execute.return_value = _make_scalars_all_result([existing_dated])
                start_only_overlap = await ac.post(
                    "/api/v1/students/me/internships",
                    json={
                        "company": "Google",
                        "role": "Backend Intern",
                        "start_date": "2026-06-01",
                        "duration_months": 2,
                    },
                )
                assert start_only_overlap.status_code == 409
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_patch_internship_proof_resets_pending_and_reenqueues():
    """PATCH /me/internships/{id}/proof attaches proof/LOR/summary, resets PENDING, re-enqueues & recalculates."""
    student_id = uuid.uuid4()
    intern_id = uuid.uuid4()
    mock_profile = SimpleNamespace(id=student_id)
    existing = _make_internship_record(
        internship_id=intern_id,
        student_id=student_id,
        proof_stage="offer_letter",
        verification_status=VerificationStatus.NEEDS_CLARIFICATION.value,
        stipend_monthly=0.0,
        start_date=date(2026, 5, 1),
        end_date=None,
    )

    mock_db = MagicMock()
    mock_db.execute = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.refresh = AsyncMock()

    app.dependency_overrides[require_student] = lambda: mock_profile
    app.dependency_overrides[get_db] = lambda: mock_db

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            with (
                patch(
                    "app.api.v1.students.enqueue_evaluation_job",
                    new=AsyncMock(),
                ) as mock_enqueue,
                patch(
                    "app.api.v1.students.recalculate_student_score",
                    new=AsyncMock(),
                ) as mock_recalc,
            ):
                # 1. Not found / different student -> 404
                mock_db.execute.return_value = _make_scalar_result(None)
                not_found_res = await ac.patch(
                    f"/api/v1/students/me/internships/{intern_id}/proof",
                    json={"proof_stage": "completion_certificate"},
                )
                assert not_found_res.status_code == 404

                # 2. Empty payload -> 400
                mock_db.execute.return_value = _make_scalar_result(existing)
                empty_res = await ac.patch(
                    f"/api/v1/students/me/internships/{intern_id}/proof",
                    json={},
                )
                assert empty_res.status_code == 400

                # 3. End date earlier than existing start_date -> 422
                mock_db.execute.return_value = _make_scalar_result(existing)
                bad_date_res = await ac.patch(
                    f"/api/v1/students/me/internships/{intern_id}/proof",
                    json={"end_date": "2026-04-01"},
                )
                assert bad_date_res.status_code == 422

                # 4. Valid completion proof + LOR + work_summary update
                mock_db.execute.return_value = _make_scalar_result(existing)
                ok_res = await ac.patch(
                    f"/api/v1/students/me/internships/{intern_id}/proof",
                    json={
                        "proof_stage": "completion_certificate",
                        "work_summary": "Built async ingestion pipeline and reduced p95 latency by 35%.",
                        "document_path": f"{student_id}/completion.pdf",
                        "document_hash": "d" * 64,
                        "document_mime_type": "application/pdf",
                        "lor_document_path": f"{student_id}/lor.pdf",
                        "lor_document_hash": "e" * 64,
                        "lor_document_mime_type": "application/pdf",
                        "end_date": "2026-07-31",
                        "stipend_monthly": 30000.0,
                    },
                )
                assert ok_res.status_code == 200
                data = ok_res.json()
                assert data["proof_stage"] == "completion_certificate"
                assert data["verification_status"] == VerificationStatus.PENDING.value
                assert data["lor_document_path"] == f"{student_id}/lor.pdf"
                assert data["end_date"] == "2026-07-31"
                assert data["stipend_monthly"] == 30000.0
                mock_enqueue.assert_awaited_once_with(
                    {
                        "achievement_type": "internship",
                        "achievement_id": str(intern_id),
                        "student_id": str(student_id),
                    }
                )
                mock_recalc.assert_awaited_once_with(student_id, mock_db)
    finally:
        app.dependency_overrides.clear()


def test_admin_extract_internship_details_includes_extended_fields():
    """_extract_achievement_title_and_details exposes extended internship metadata for triage."""
    item = _make_internship_record(
        company="Stripe",
        role="Backend Engineer",
        entry_type="job_offer",
        proof_stage="payslip",
        start_date=date(2026, 6, 1),
        end_date=date(2026, 11, 30),
        duration_months=6,
        stipend_monthly=50000.0,
        ctc_annual=2400000.0,
        work_summary="Built idempotent ledger endpoints.",
        lor_document_path="student/lor.pdf",
    )
    title, details = _extract_achievement_title_and_details("internships", item)
    assert title == "Backend Engineer @ Stripe"
    assert details == {
        "company": "Stripe",
        "role": "Backend Engineer",
        "entry_type": "job_offer",
        "proof_stage": "payslip",
        "start_date": "2026-06-01",
        "end_date": "2026-11-30",
        "duration_months": 6,
        "stipend_monthly": 50000.0,
        "ctc_annual": 2400000.0,
        "work_summary": "Built idempotent ledger endpoints.",
        "lor_document_path": "student/lor.pdf",
    }
