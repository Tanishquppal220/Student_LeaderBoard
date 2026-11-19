import uuid

import pytest
from httpx import AsyncClient


async def _register_student(client: AsyncClient, name="Badge Student", cgpa=9.2):
    suffix = uuid.uuid4().hex[:6]
    email = f"badge.{suffix}@univ.edu"
    password = "Password123!"
    reg_num = f"2026{int(uuid.uuid4().int % 1000000):06d}"

    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": name,
            "registration_number": reg_num,
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
            "cgpa": cgpa,
        },
    )
    assert reg_res.status_code == 201
    profile_id = reg_res.json()["student_profile"]["id"]

    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    return profile_id, headers


@pytest.mark.asyncio
async def test_get_my_badges_returns_twelve_definitions(client: AsyncClient):
    """Verify /badges/me returns the 12 badges with Dean's List and Academic Scholar unlocked for 9.2 CGPA."""
    _, headers = await _register_student(client, cgpa=9.2)

    res = await client.get("/api/v1/badges/me", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["total_available"] == 12
    assert len(data["all_badges"]) == 12
    assert (
        data["total_unlocked"] >= 2
    )  # Dean's List and Academic Scholar should be unlocked

    badge_ids = [b["id"] for b in data["earned_badges"]]
    assert "deans_list" in badge_ids
    assert "academic_scholar" in badge_ids


@pytest.mark.asyncio
async def test_get_student_badges_by_id(client: AsyncClient):
    """Verify any authenticated user can view another student's badge collection."""
    student_a_id, _ = await _register_student(client, name="Alice Scholar", cgpa=8.5)
    _, headers_b = await _register_student(client, name="Bob Inquirer", cgpa=7.5)

    res = await client.get(f"/api/v1/badges/students/{student_a_id}", headers=headers_b)
    assert res.status_code == 200
    data = res.json()

    assert data["student_id"] == student_a_id
    assert "academic_scholar" in [b["id"] for b in data["earned_badges"]]
