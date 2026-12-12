import uuid

import pytest
from httpx import AsyncClient

from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token, get_password_hash
from app.models.connected_account import PlatformType
from app.models.user import User, UserRole
from app.services.platforms.base import PlatformMetrics


async def _create_student_auth(client: AsyncClient, prefix: str = "scoring_stu"):
    suffix = uuid.uuid4().hex[:6]
    email = f"{prefix}.{suffix}@univ.edu"
    password = "Password123!"

    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "name": f"Student {prefix}",
            "registration_number": f"2026{int(uuid.uuid4().int % 1000000):06d}",
            "program": "BTech",
            "branch": "CSE",
            "batch": 2026,
            "cgpa": 8.75,
        },
    )
    assert reg_resp.status_code == 201
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def _create_admin_auth():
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
async def test_get_active_scoring_weights(client: AsyncClient):
    resp = await client.get("/api/v1/scoring/weights/active")
    assert resp.status_code == 200
    data = resp.json()
    assert data["is_active"] is True
    assert "cgpa" in data["weights"]
    assert "github" in data["weights"]
    assert "leetcode" in data["weights"]
    assert sum(data["weights"].values()) == 100.0


@pytest.mark.asyncio
async def test_admin_update_scoring_weights(client: AsyncClient):
    headers = await _create_admin_auth()

    # 1. Invalid weights summing to 90%
    bad_payload = {
        "weights": {
            "cgpa": 20.0,
            "projects": 15.0,
            "hackathons": 15.0,
            "certifications": 10.0,
            "internships": 10.0,
            "github": 5.0,
            "leetcode": 5.0,
            "publications": 5.0,
            "moocs_workshops": 5.0,
        },
        "notes": "Under 100% total",
    }
    bad_resp = await client.post(
        "/api/v1/scoring/weights", json=bad_payload, headers=headers
    )
    assert bad_resp.status_code == 422

    # 2. Valid weights summing to 100%
    valid_payload = {
        "weights": {
            "cgpa": 30.0,
            "projects": 15.0,
            "hackathons": 15.0,
            "certifications": 10.0,
            "internships": 10.0,
            "github": 5.0,
            "leetcode": 5.0,
            "publications": 5.0,
            "moocs_workshops": 5.0,
        },
        "notes": "Admin updated formula to 30% CGPA",
    }
    good_resp = await client.post(
        "/api/v1/scoring/weights", json=valid_payload, headers=headers
    )
    assert good_resp.status_code == 201
    res_data = good_resp.json()
    assert res_data["weights"]["cgpa"] == 30.0
    assert res_data["version"] >= 2


@pytest.mark.asyncio
async def test_student_score_breakdown_endpoint(client: AsyncClient):
    headers = await _create_student_auth(client, "breakdown_stu")
    resp = await client.get("/api/v1/scoring/breakdown/me", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert "composite_score" in data
    assert "dimensions" in data
    assert "cgpa" in data["dimensions"]
    assert "projects" in data["dimensions"]
    assert data["dimensions"]["cgpa"]["normalized"] == 87.5


@pytest.mark.asyncio
async def test_github_oauth_unconfigured_graceful_error(
    client: AsyncClient, monkeypatch
):
    from app.services.platforms.github import settings as gh_settings

    monkeypatch.setattr(gh_settings, "GITHUB_CLIENT_ID", "")
    headers = await _create_student_auth(client, "gh_auth_stu")
    resp = await client.get("/api/v1/platforms/github/authorize", headers=headers)
    assert resp.status_code == 503
    assert "GitHub OAuth is not configured" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_leetcode_connect_and_disconnect(client: AsyncClient, monkeypatch):
    headers = await _create_student_auth(client, "lc_stu")
    lc_username = f"test_lc_{uuid.uuid4().hex[:8]}"

    # Mock LeetCode provider fetch_metrics
    mock_metrics = PlatformMetrics(
        platform=PlatformType.LEETCODE,
        username=lc_username,
        display_name="Test Coder",
        avatar_url=None,
        profile_url=f"https://leetcode.com/{lc_username}/",
        stats={
            "total_solved": 150,
            "easy_solved": 80,
            "medium_solved": 50,
            "hard_solved": 20,
            "contest_rating": 1650.0,
        },
        normalized_score=55.4,
    )

    from app.services.platforms.leetcode import LeetCodeProvider

    async def mock_fetch(self, username, access_token=None):
        return mock_metrics

    monkeypatch.setattr(LeetCodeProvider, "fetch_metrics", mock_fetch)

    # 1. Connect LeetCode
    connect_resp = await client.post(
        "/api/v1/platforms/leetcode/connect",
        json={"username": lc_username},
        headers=headers,
    )
    assert connect_resp.status_code == 200
    acc_data = connect_resp.json()
    assert acc_data["platform"] == "leetcode"
    assert acc_data["username"] == lc_username
    assert acc_data["score"] == 55.4

    # 2. Check connected accounts list
    list_resp = await client.get("/api/v1/platforms/accounts", headers=headers)
    assert list_resp.status_code == 200
    accounts = list_resp.json()
    assert any(a["platform"] == "leetcode" for a in accounts)

    # 3. Disconnect LeetCode
    del_resp = await client.delete("/api/v1/platforms/leetcode", headers=headers)
    assert del_resp.status_code == 204
