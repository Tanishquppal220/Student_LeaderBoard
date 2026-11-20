import uuid

import pytest
from httpx import AsyncClient

from app.core.database import AsyncSessionLocal
from app.core.security import create_access_token, get_password_hash
from app.models.user import StudentProfile, User, UserRole
from app.services.scoring import recalculate_student_score


async def _create_test_student(
    name: str,
    reg_no: str,
    program: str,
    branch: str,
    batch: int,
    cgpa: float,
    is_verified: bool = True,
    github_score: float = 0.0,
    leetcode_score: float = 0.0,
) -> StudentProfile:
    async with AsyncSessionLocal() as session:
        uid = uuid.uuid4()
        user = User(
            id=uid,
            email=f"{name.lower().replace(' ', '_')}_{uid.hex[:4]}@univ.edu",
            password_hash=get_password_hash("TestPass123!"),
            role=UserRole.STUDENT,
            is_active=True,
        )
        session.add(user)
        await session.flush()

        profile = StudentProfile(
            user_id=uid,
            name=name,
            registration_number=reg_no,
            program=program,
            branch=branch,
            batch=batch,
            cgpa=cgpa,
            github_score=github_score,
            leetcode_score=leetcode_score,
            composite_score=0.0,
            is_verified=is_verified,
        )
        session.add(profile)
        await session.commit()
        await session.refresh(profile)

        # Recalculate score and sync to Redis ZSET
        await recalculate_student_score(profile.id, session)
        await session.refresh(profile)
        return profile


@pytest.mark.asyncio
async def test_get_leaderboard_public_endpoint(client: AsyncClient):
    """Verify GET /api/v1/leaderboard returns ranked verified students."""
    unique_tag = f"Tag_{uuid.uuid4().hex[:6]}"
    # Seed 2 verified students and 1 unverified student
    p1 = await _create_test_student(
        f"Alice Verified {unique_tag}",
        f"2028{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "CSE",
        2028,
        9.5,
    )
    p2 = await _create_test_student(
        f"Bob Verified {unique_tag}",
        f"2028{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "CSE",
        2028,
        7.5,
    )
    p_unverified = await _create_test_student(
        f"Charlie Ghost {unique_tag}",
        f"2028{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "CSE",
        2028,
        9.9,
        is_verified=False,
    )

    resp = await client.get(
        f"/api/v1/leaderboard?dimension=overall&batch=2028&size=50&search={unique_tag}"
    )
    assert resp.status_code == 200
    data = resp.json()

    assert "items" in data
    assert "total" in data
    assert data["dimension"] == "overall"

    item_ids = [item["id"] for item in data["items"]]
    assert str(p1.id) in item_ids
    assert str(p2.id) in item_ids
    # Unverified student must be excluded
    assert str(p_unverified.id) not in item_ids

    # Ranks must be contiguous starting from 1
    assert data["items"][0]["rank"] == 1


@pytest.mark.asyncio
async def test_leaderboard_dimensions(client: AsyncClient):
    """Verify dimension-specific rankings for Coding, Academics, and Innovation."""
    for dim in ["overall", "coding", "academics", "innovation"]:
        resp = await client.get(f"/api/v1/leaderboard?dimension={dim}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["dimension"] == dim
        if data["items"]:
            assert "dimension_score" in data["items"][0]


@pytest.mark.asyncio
async def test_leaderboard_cohort_filtering(client: AsyncClient):
    """Verify filtering by program, branch, batch, and search."""
    target_batch = 2027
    unique_reg = f"9999{int(uuid.uuid4().int % 10000):04d}"
    await _create_test_student(
        "Special Student", unique_reg, "MTech", "AI", target_batch, 8.8
    )

    # 1. Filter by batch
    resp_batch = await client.get(f"/api/v1/leaderboard?batch={target_batch}")
    assert resp_batch.status_code == 200
    batch_items = resp_batch.json()["items"]
    assert all(item["batch"] == target_batch for item in batch_items)

    # 2. Search by registration number
    resp_search = await client.get(f"/api/v1/leaderboard?search={unique_reg}")
    assert resp_search.status_code == 200
    search_items = resp_search.json()["items"]
    assert len(search_items) >= 1
    assert search_items[0]["registration_number"] == unique_reg


@pytest.mark.asyncio
async def test_leaderboard_podium_endpoint(client: AsyncClient):
    """Verify GET /api/v1/leaderboard/podium returns top 3 students."""
    resp = await client.get("/api/v1/leaderboard/podium?dimension=overall")
    assert resp.status_code == 200
    data = resp.json()
    assert "rank_1" in data
    assert "rank_2" in data
    assert "rank_3" in data
    if data["rank_1"]:
        assert data["rank_1"]["rank"] == 1


@pytest.mark.asyncio
async def test_get_my_rank_authenticated_student(client: AsyncClient):
    """Verify GET /api/v1/leaderboard/rank/me returns student standing."""
    student_profile = await _create_test_student(
        "Self Rank Student",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "IT",
        2026,
        9.1,
    )

    token = create_access_token(
        data={"sub": str(student_profile.user_id), "role": "student"}
    )
    headers = {"Authorization": f"Bearer {token}"}

    resp = await client.get(
        "/api/v1/leaderboard/rank/me?dimension=overall", headers=headers
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["overall_rank"] is not None
    assert data["cohort_rank"] is not None
    assert data["total_verified"] >= 1
    assert data["program"] == "BTech"
    assert data["branch"] == "IT"
    assert data["batch"] == 2026


@pytest.mark.asyncio
async def test_public_student_showcase_requires_auth(client: AsyncClient):
    """Verify GET /api/v1/leaderboard/students/{id}/public requires login."""
    target_student = await _create_test_student(
        "Showcase Target",
        f"2025{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "CSE",
        2025,
        8.4,
    )

    # 1. Unauthenticated request should be rejected with 401
    unauth_resp = await client.get(
        f"/api/v1/leaderboard/students/{target_student.id}/public"
    )
    assert unauth_resp.status_code == 401

    # 2. Authenticated student should be able to view verified showcase
    viewer_student = await _create_test_student(
        "Viewer Student",
        f"2025{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "CSE",
        2025,
        7.8,
    )
    viewer_token = create_access_token(
        data={"sub": str(viewer_student.user_id), "role": "student"}
    )
    headers = {"Authorization": f"Bearer {viewer_token}"}

    auth_resp = await client.get(
        f"/api/v1/leaderboard/students/{target_student.id}/public", headers=headers
    )
    assert auth_resp.status_code == 200
    data = auth_resp.json()

    assert data["id"] == str(target_student.id)
    assert data["name"] == "Showcase Target"
    assert data["registration_number"] == target_student.registration_number
    assert "email" not in data  # Sensitive email must not be exposed
    assert "breakdown" in data
