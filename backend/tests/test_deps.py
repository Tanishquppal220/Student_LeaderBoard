import uuid

import pytest
from httpx import AsyncClient

from app.core.database import AsyncSessionLocal
from app.core.security import (
    create_access_token,
    create_refresh_token,
    get_password_hash,
)
from app.models.user import StudentProfile, User, UserRole


@pytest.mark.asyncio
async def test_auth_guards_missing_and_invalid_tokens(client: AsyncClient):
    """Ensure endpoints strictly reject requests without valid Bearer tokens."""
    # 1. No token
    res = await client.get("/api/v1/auth/verify-token")
    assert res.status_code == 401

    # 2. Invalid / malformed token
    res = await client.get(
        "/api/v1/auth/verify-token",
        headers={"Authorization": "Bearer invalid.token.payload"},
    )
    assert res.status_code == 401

    # 3. Refresh token passed instead of access token
    refresh_token = create_refresh_token(data={"sub": str(uuid.uuid4())})
    res = await client.get(
        "/api/v1/auth/verify-token",
        headers={"Authorization": f"Bearer {refresh_token}"},
    )
    assert res.status_code == 401
    assert "access token required" in res.json()["detail"]


@pytest.mark.asyncio
async def test_student_and_admin_role_authorization(client: AsyncClient):
    """Test full authorization matrix for Student and Admin roles."""
    async with AsyncSessionLocal() as session:
        # 1. Seed Student User + Profile
        student_user = User(
            email=f"test.student.{uuid.uuid4().hex[:6]}@univ.edu",
            password_hash=get_password_hash("Password123!"),
            role=UserRole.STUDENT,
        )
        session.add(student_user)
        await session.flush()

        student_profile = StudentProfile(
            user_id=student_user.id,
            name="Rahul Sharma",
            registration_number=f"2026{int(uuid.uuid4().int % 1000000):06d}",
            program="BTech",
            branch="CSE",
            batch=2024,
            cgpa=9.10,
        )
        session.add(student_profile)

        # 2. Seed Admin User
        admin_user = User(
            email=f"admin.{uuid.uuid4().hex[:6]}@univ.edu",
            password_hash=get_password_hash("AdminPass123!"),
            role=UserRole.ADMIN,
        )
        session.add(admin_user)
        await session.commit()

        student_user_id = str(student_user.id)
        admin_user_id = str(admin_user.id)

    student_token = create_access_token(
        data={"sub": student_user_id, "role": "student"}
    )
    admin_token = create_access_token(data={"sub": admin_user_id, "role": "admin"})

    student_headers = {"Authorization": f"Bearer {student_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Verify both can access general verified-token route
    res = await client.get("/api/v1/auth/verify-token", headers=student_headers)
    assert res.status_code == 200
    assert res.json()["user_id"] == student_user_id

    res = await client.get("/api/v1/auth/verify-token", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["user_id"] == admin_user_id

    # Test student-only route
    res = await client.get("/api/v1/auth/student-only", headers=student_headers)
    assert res.status_code == 200
    assert res.json()["name"] == "Rahul Sharma"

    res = await client.get("/api/v1/auth/student-only", headers=admin_headers)
    assert res.status_code == 403  # Admin cannot access student-only route

    # Test admin-only route
    res = await client.get("/api/v1/auth/admin-only", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["email"].startswith("admin.")

    res = await client.get("/api/v1/auth/admin-only", headers=student_headers)
    assert res.status_code == 403  # Student cannot access admin-only route
