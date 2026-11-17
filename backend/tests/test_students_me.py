import uuid

import pytest
from httpx import AsyncClient

from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token, get_password_hash
from app.models.user import User, UserRole


@pytest.mark.asyncio
async def test_get_and_update_my_profile(client: AsyncClient):
    """Test retrieving and updating own student profile."""
    suffix = uuid.uuid4().hex[:6]
    email = f"student.{suffix}@univ.edu"
    password = "SecurePassword123!"

    # 1. Register student
    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "Dev Sharma",
            "roll_number": f"ROLL-{suffix}",
            "branch": "CSE",
            "year": 2,
            "cgpa": 8.00,
        },
    )
    assert reg_res.status_code == 201

    # 2. Login
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. GET /api/v1/students/me
    get_res = await client.get("/api/v1/students/me", headers=headers)
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["name"] == "Dev Sharma"
    assert data["branch"] == "CSE"
    assert data["year"] == 2
    assert data["cgpa"] == 8.00
    assert data["is_verified"] is False
    assert data["certifications"] == []
    assert data["hackathons"] == []
    assert data["mooc_courses"] == []
    assert data["projects"] == []

    # 4. PUT /api/v1/students/me
    update_payload = {
        "name": "Devendra Sharma",
        "cgpa": 9.35,
        "year": 3,
        "github_username": "dev-sharma-2026",
    }
    put_res = await client.put(
        "/api/v1/students/me",
        json=update_payload,
        headers=headers,
    )
    assert put_res.status_code == 200
    updated_data = put_res.json()
    assert updated_data["name"] == "Devendra Sharma"
    assert updated_data["cgpa"] == 9.35
    assert updated_data["year"] == 3
    assert updated_data["github_username"] == "dev-sharma-2026"
    assert updated_data["branch"] == "CSE"  # Unchanged field remains intact


@pytest.mark.asyncio
async def test_update_profile_validation_rejection(client: AsyncClient):
    """Ensure invalid profile update inputs return 422 Unprocessable Entity."""
    suffix = uuid.uuid4().hex[:6]
    email = f"student.{suffix}@univ.edu"
    password = "SecurePassword123!"

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "Validation Test",
            "roll_number": f"ROLL-{suffix}",
            "branch": "ECE",
            "year": 1,
        },
    )

    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Invalid CGPA (> 10.0)
    res1 = await client.put(
        "/api/v1/students/me",
        json={"cgpa": 11.5},
        headers=headers,
    )
    assert res1.status_code == 422

    # 2. Invalid GitHub username (starts with hyphen)
    res2 = await client.put(
        "/api/v1/students/me",
        json={"github_username": "-invalid"},
        headers=headers,
    )
    assert res2.status_code == 422


@pytest.mark.asyncio
async def test_admin_cannot_access_student_me(client: AsyncClient):
    """Ensure admin account receives 403 Forbidden on /students/me."""
    async with AsyncSessionLocal() as session:
        admin_user = User(
            email=f"admin.{uuid.uuid4().hex[:6]}@univ.edu",
            password_hash=get_password_hash("AdminPass123!"),
            role=UserRole.ADMIN,
        )
        session.add(admin_user)
        await session.commit()
        admin_id = str(admin_user.id)

    token = create_access_token(data={"sub": admin_id, "role": "admin"})
    res = await client.get(
        "/api/v1/students/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 403
    assert "student role required" in res.json()["detail"].lower()
