import uuid

import pytest
from httpx import AsyncClient

from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token, get_password_hash
from app.models.user import User, UserRole


async def _create_admin_and_get_auth(client: AsyncClient):
    """Seed an admin user in PostgreSQL and return their Authorization headers."""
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
async def test_admin_endpoints_require_admin_role(client: AsyncClient):
    """Assert students cannot access administrative management endpoints."""
    # Register regular student
    suffix = uuid.uuid4().hex[:6]
    email = f"student.{suffix}@univ.edu"
    password = "Password123!"
    reg_num = f"2026{int(uuid.uuid4().int % 1000000):06d}"

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": "Standard Student",
            "registration_number": reg_num,
            "program": "BTech",
            "branch": "CSE",
            "batch": 2028,
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    student_token = login_res.json()["access_token"]
    student_headers = {"Authorization": f"Bearer {student_token}"}

    # Student tries to list students via admin route
    res = await client.get("/api/v1/admin/students", headers=student_headers)
    assert res.status_code == 403
    assert "administrator access required" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_admin_list_and_filter_students(client: AsyncClient):
    """Test admin paginated listing and multi-attribute filters."""
    admin_headers = await _create_admin_and_get_auth(client)

    # Register two distinct students
    s1 = uuid.uuid4().hex[:6]
    s2 = uuid.uuid4().hex[:6]
    reg1 = f"2025{int(uuid.uuid4().int % 1000000):06d}"
    reg2 = f"2027{int(uuid.uuid4().int % 1000000):06d}"

    await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"s1.{s1}@univ.edu",
            "password": "Password123!",
            "name": f"Alpha-{s1}",
            "registration_number": reg1,
            "program": "BTech",
            "branch": "Mechanical",
            "batch": 2025,
        },
    )
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"s2.{s2}@univ.edu",
            "password": "Password123!",
            "name": f"Beta-{s2}",
            "registration_number": reg2,
            "program": "MTech",
            "branch": "Civil",
            "batch": 2027,
        },
    )

    # 1. Admin lists all students
    list_res = await client.get(
        "/api/v1/admin/students?page=1&size=20", headers=admin_headers
    )
    assert list_res.status_code == 200
    data = list_res.json()
    assert data["total"] >= 2
    assert "items" in data
    assert "pages" in data

    # 1b. Test page-based and skip-based pagination continuity
    p1_res = await client.get(
        "/api/v1/admin/students?page=1&size=1", headers=admin_headers
    )
    p2_res = await client.get(
        "/api/v1/admin/students?page=2&size=1", headers=admin_headers
    )
    assert p1_res.status_code == 200 and p2_res.status_code == 200
    p1_item = p1_res.json()["items"][0]["id"]
    p2_item = p2_res.json()["items"][0]["id"]
    assert p1_item != p2_item

    s0_res = await client.get(
        "/api/v1/admin/students?skip=0&limit=1", headers=admin_headers
    )
    s1_res = await client.get(
        "/api/v1/admin/students?skip=1&limit=1", headers=admin_headers
    )
    assert s0_res.status_code == 200 and s1_res.status_code == 200
    assert s0_res.json()["items"][0]["id"] == p1_item
    assert s1_res.json()["items"][0]["id"] == p2_item

    # 2. Filter by branch
    mech_res = await client.get(
        "/api/v1/admin/students?branch=Mechanical", headers=admin_headers
    )
    assert mech_res.status_code == 200
    for student in mech_res.json()["items"]:
        assert student["branch"] == "Mechanical"

    # 2b. Filter by program
    prog_res = await client.get(
        "/api/v1/admin/students?program=MTech", headers=admin_headers
    )
    assert prog_res.status_code == 200
    for student in prog_res.json()["items"]:
        assert student["program"] == "MTech"

    # 2c. Filter by batch
    batch_res = await client.get(
        "/api/v1/admin/students?batch=2025", headers=admin_headers
    )
    assert batch_res.status_code == 200
    for student in batch_res.json()["items"]:
        assert student["batch"] == 2025

    # 3. Search query by registration number
    search_reg_res = await client.get(
        f"/api/v1/admin/students?search={reg1}", headers=admin_headers
    )
    assert search_reg_res.status_code == 200
    assert search_reg_res.json()["total"] == 1
    assert search_reg_res.json()["items"][0]["registration_number"] == reg1

    # 4. Search query by name
    search_res = await client.get(
        f"/api/v1/admin/students?search=Alpha-{s1}", headers=admin_headers
    )
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 1
    assert search_res.json()["items"][0]["name"] == f"Alpha-{s1}"


@pytest.mark.asyncio
async def test_admin_verify_and_delete_student_workflow(client: AsyncClient):
    """Test admin verification approval and deletion workflows."""
    admin_headers = await _create_admin_and_get_auth(client)

    suffix = uuid.uuid4().hex[:6]
    reg_num = f"2026{int(uuid.uuid4().int % 1000000):06d}"
    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": f"verify.{suffix}@univ.edu",
            "password": "Password123!",
            "name": "Unverified Student",
            "registration_number": reg_num,
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
        },
    )
    profile_id = reg_res.json()["student_profile"]["id"]
    assert reg_res.json()["student_profile"]["is_verified"] is False

    # 1. Admin verifies student
    patch_res = await client.patch(
        f"/api/v1/admin/students/{profile_id}/verify",
        headers=admin_headers,
        json={"is_verified": True},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_verified"] is True

    # 2. Admin retrieves full details of student
    detail_res = await client.get(
        f"/api/v1/admin/students/{profile_id}",
        headers=admin_headers,
    )
    assert detail_res.status_code == 200
    assert detail_res.json()["is_verified"] is True

    # 3. Admin deletes student
    del_res = await client.delete(
        f"/api/v1/admin/students/{profile_id}",
        headers=admin_headers,
    )
    assert del_res.status_code == 204

    # 4. Confirm student is gone
    not_found_res = await client.get(
        f"/api/v1/admin/students/{profile_id}",
        headers=admin_headers,
    )
    assert not_found_res.status_code == 404
