import io
import uuid
from unittest.mock import patch

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token, get_password_hash
from app.models.user import User, UserRole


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


async def _create_admin():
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
    token = create_access_token(data={"sub": str(admin_id), "role": "admin"})
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_upload_document_unauthorized(client: AsyncClient):
    fake_file = io.BytesIO(b"%PDF-1.4 mock pdf content")
    res = await client.post(
        "/api/v1/uploads/document",
        files={"file": ("test.pdf", fake_file, "application/pdf")},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_upload_document_success_and_retrieval(client: AsyncClient):
    headers, student_id = await _register_student(client, "uploader1")

    # 1. Upload valid PDF
    pdf_bytes = b"%PDF-1.4 sample verified certificate header content"
    res = await client.post(
        "/api/v1/uploads/document",
        headers=headers,
        files={"file": ("aws_cert.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert res.status_code == 201
    data = res.json()
    assert "document_path" in data
    assert "document_hash" in data
    assert data["mime_type"] == "application/pdf"
    assert data["size_bytes"] == len(pdf_bytes)

    # 2. Retrieve document by owner student
    doc_path = data["document_path"]
    filename = doc_path.split("/")[-1]
    get_res = await client.get(
        f"/api/v1/uploads/document/{student_id}/{filename}",
        headers=headers,
    )
    assert get_res.status_code == 200
    assert get_res.content == pdf_bytes

    # 3. Retrieve document by admin
    admin_headers = await _create_admin()
    admin_get_res = await client.get(
        f"/api/v1/uploads/document/{student_id}/{filename}",
        headers=admin_headers,
    )
    assert admin_get_res.status_code == 200
    assert admin_get_res.content == pdf_bytes

    # 4. Another student cannot retrieve student 1's document
    other_headers, _ = await _register_student(client, "uploader2")
    unauth_get_res = await client.get(
        f"/api/v1/uploads/document/{student_id}/{filename}",
        headers=other_headers,
    )
    assert unauth_get_res.status_code == 403


@pytest.mark.asyncio
async def test_upload_unsupported_mime_type(client: AsyncClient):
    headers, _ = await _register_student(client, "uploader_mime")
    res = await client.post(
        "/api/v1/uploads/document",
        headers=headers,
        files={
            "file": ("malicious.exe", io.BytesIO(b"MZ..."), "application/x-dosexec")
        },
    )
    assert res.status_code == 400
    assert "not supported" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_upload_empty_file(client: AsyncClient):
    headers, _ = await _register_student(client, "uploader_empty")
    res = await client.post(
        "/api/v1/uploads/document",
        headers=headers,
        files={"file": ("empty.pdf", io.BytesIO(b""), "application/pdf")},
    )
    assert res.status_code == 400
    assert "empty" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_upload_file_exceeds_max_size(client: AsyncClient):
    headers, _ = await _register_student(client, "uploader_oversize")
    # Simulate a small MAX_UPLOAD_SIZE_BYTES
    with patch.object(settings, "MAX_UPLOAD_SIZE_BYTES", 100):
        res = await client.post(
            "/api/v1/uploads/document",
            headers=headers,
            files={"file": ("large.pdf", io.BytesIO(b"A" * 200), "application/pdf")},
        )
        assert res.status_code == 400
        assert "exceeds maximum allowed limit" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_duplicate_file_plagiarism_detection(client: AsyncClient):
    student1_headers, _ = await _register_student(client, "student_original")
    student2_headers, _ = await _register_student(client, "student_copycat")

    shared_pdf_bytes = (
        f"%PDF-1.4 identical unique certificate {uuid.uuid4().hex}".encode()
    )

    # Student 1 uploads and attaches to Certification
    res1 = await client.post(
        "/api/v1/uploads/document",
        headers=student1_headers,
        files={"file": ("cert1.pdf", io.BytesIO(shared_pdf_bytes), "application/pdf")},
    )
    assert res1.status_code == 201
    doc_data = res1.json()

    # Save to Certification record for Student 1
    cert_res = await client.post(
        "/api/v1/students/me/certifications",
        headers=student1_headers,
        json={
            "title": "AWS Solutions Architect",
            "issuer": "Amazon Web Services",
            "document_path": doc_data["document_path"],
            "document_hash": doc_data["document_hash"],
            "document_mime_type": doc_data["mime_type"],
        },
    )
    assert cert_res.status_code == 201

    # Student 2 attempts to upload the exact same document
    res2 = await client.post(
        "/api/v1/uploads/document",
        headers=student2_headers,
        files={
            "file": ("stolen_cert.pdf", io.BytesIO(shared_pdf_bytes), "application/pdf")
        },
    )
    assert res2.status_code == 409
    assert "duplicate document detected" in res2.json()["detail"].lower()
