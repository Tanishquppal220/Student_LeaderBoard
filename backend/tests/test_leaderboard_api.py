import math
import uuid
from unittest.mock import patch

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
    innovation_score: float = 0.0,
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
            innovation_score=innovation_score,
            is_verified=is_verified,
        )
        session.add(profile)
        await session.commit()
        await session.refresh(profile)

        # Recalculate score and sync to Redis ZSET
        await recalculate_student_score(profile.id, session)
        await session.refresh(profile)

        if github_score > 0.0 or leetcode_score > 0.0 or innovation_score > 0.0:
            if github_score > 0.0:
                profile.github_score = github_score
            if leetcode_score > 0.0:
                profile.leetcode_score = leetcode_score
            if innovation_score > 0.0:
                profile.innovation_score = innovation_score
            await session.commit()
            await session.refresh(profile)
            from app.services.scoring import sync_student_to_leaderboard

            await sync_student_to_leaderboard(profile, {})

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


@pytest.mark.asyncio
async def test_leaderboard_served_from_redis_without_db_query(client: AsyncClient):
    """Verify GET /api/v1/leaderboard is served 100% from Redis ZSET without DB queries."""
    await _create_test_student(
        "Student Alpha",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "CSE",
        2026,
        9.8,
    )
    await _create_test_student(
        "Student Beta",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "CSE",
        2026,
        8.5,
    )
    await _create_test_student(
        "Student Gamma",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "CSE",
        2026,
        7.2,
    )

    executed_statements = []
    from sqlalchemy.ext.asyncio import AsyncSession

    original_execute = AsyncSession.execute

    async def spy_execute(self, statement, *args, **kwargs):
        executed_statements.append(str(statement))
        return await original_execute(self, statement, *args, **kwargs)

    with patch.object(AsyncSession, "execute", new=spy_execute):
        resp = await client.get("/api/v1/leaderboard?dimension=overall&page=1&size=10")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 3
        assert len(data["items"]) >= 3
        # Assert NO SQL statements were executed!
        assert len(executed_statements) == 0, (
            f"Expected 0 DB queries, got {len(executed_statements)}: {executed_statements}"
        )


@pytest.mark.asyncio
async def test_leaderboard_podium_served_from_redis(client: AsyncClient):
    """Verify GET /api/v1/leaderboard/podium is served directly from Redis ZSET without DB queries."""
    executed_statements = []
    from sqlalchemy.ext.asyncio import AsyncSession

    original_execute = AsyncSession.execute

    async def spy_execute(self, statement, *args, **kwargs):
        executed_statements.append(str(statement))
        return await original_execute(self, statement, *args, **kwargs)

    with patch.object(AsyncSession, "execute", new=spy_execute):
        resp = await client.get("/api/v1/leaderboard/podium?dimension=overall")
        assert resp.status_code == 200
        data = resp.json()
        assert data["rank_1"] is not None
        assert len(executed_statements) == 0, (
            f"Expected 0 DB queries, got {len(executed_statements)}: {executed_statements}"
        )


@pytest.mark.asyncio
async def test_leaderboard_cold_cache_aside_hydration(client: AsyncClient):
    """Verify that if profile cache keys are missing in Redis, cache-aside hydration recovers them from DB."""
    from app.core.redis import _student_profile_key, get_redis

    student = await _create_test_student(
        "Student ColdCache",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "CSE",
        2026,
        9.9,
    )

    r = await get_redis()
    sid = str(student.id)
    await r.delete(_student_profile_key(sid))

    # Confirm cache is currently empty
    assert await r.get(_student_profile_key(sid)) is None

    from app.core.redis import zget_student_rank

    rank = await zget_student_rank("overall", sid)
    assert rank is not None
    page = (rank - 1) // 20 + 1

    # Fetch leaderboard for the page where the student is ranked - cache-aside should hydrate missing profile
    resp = await client.get(
        f"/api/v1/leaderboard?dimension=overall&page={page}&size=20"
    )
    assert resp.status_code == 200
    data = resp.json()

    # The student should be in the response
    matching = [it for it in data["items"] if str(it["id"]) == sid]
    assert len(matching) == 1
    assert matching[0]["name"] == "Student ColdCache"

    # And Redis profile cache should now be populated again
    cached = await r.get(_student_profile_key(sid))
    assert cached is not None


@pytest.mark.asyncio
async def test_unverified_student_purged_from_redis(client: AsyncClient):
    """Verify that unverified students are purged from ZSET and profile cache."""
    from app.core.redis import _student_profile_key, get_redis, zget_student_rank
    from app.services.scoring import sync_student_to_leaderboard

    student = await _create_test_student(
        "Student Toggle",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        "CSE",
        2026,
        9.0,
    )
    sid = str(student.id)

    # Check initially ranked
    assert await zget_student_rank("overall", sid) is not None
    r = await get_redis()
    assert await r.get(_student_profile_key(sid)) is not None

    # Unverify student and sync
    student.is_verified = False
    await sync_student_to_leaderboard(student, {})

    # Student must be purged from ZSET and profile cache
    assert await zget_student_rank("overall", sid) is None
    assert await r.get(_student_profile_key(sid)) is None


@pytest.mark.asyncio
async def test_leaderboard_cohort_filtering_innovation_dimension(client: AsyncClient):
    """Verify cohort-filtered Innovation leaderboard orders by innovation_score, NOT composite_score."""
    cohort_branch = f"INNOV_{uuid.uuid4().hex[:4].upper()}"
    cohort_batch = 2026

    # Student A has high CGPA (high composite score), but low innovation score
    student_a = await _create_test_student(
        name="Student Academic Heavy",
        reg_no=f"2026{int(uuid.uuid4().int % 100000):05d}",
        program="BTech",
        branch=cohort_branch,
        batch=cohort_batch,
        cgpa=9.9,
        innovation_score=10.0,
    )

    # Student B has lower CGPA (lower composite score), but much higher innovation score
    student_b = await _create_test_student(
        name="Student Builder Heavy",
        reg_no=f"2026{int(uuid.uuid4().int % 100000):05d}",
        program="BTech",
        branch=cohort_branch,
        batch=cohort_batch,
        cgpa=6.5,
        innovation_score=95.0,
    )

    # Verify Student A has higher composite score than Student B
    assert student_a.composite_score > student_b.composite_score

    # Query leaderboard with cohort filter on INNOVATION dimension
    resp = await client.get(
        f"/api/v1/leaderboard?dimension=innovation&branch={cohort_branch}&batch={cohort_batch}"
    )
    assert resp.status_code == 200
    data = resp.json()
    items = data["items"]
    assert len(items) >= 2

    # Student B must be ranked #1 because Student B has the higher innovation_score!
    assert items[0]["id"] == str(student_b.id)
    assert items[0]["dimension_score"] == 95.0
    assert items[1]["id"] == str(student_a.id)
    assert items[1]["dimension_score"] == 10.0


@pytest.mark.asyncio
async def test_leaderboard_out_of_bounds_pagination_served_from_redis(
    client: AsyncClient,
):
    """Verify requesting page beyond redis_total returns empty items from Redis with 0 DB queries."""
    executed_statements = []
    from sqlalchemy.ext.asyncio import AsyncSession

    original_execute = AsyncSession.execute

    async def spy_execute(self, statement, *args, **kwargs):
        executed_statements.append(str(statement))
        return await original_execute(self, statement, *args, **kwargs)

    with patch.object(AsyncSession, "execute", new=spy_execute):
        resp = await client.get(
            "/api/v1/leaderboard?dimension=overall&page=9999&size=20"
        )
        assert resp.status_code == 200
        data = resp.json()

        assert data["items"] == []
        assert data["page"] == 9999
        assert data["total"] > 0
        assert data["pages"] == math.ceil(data["total"] / 20)
        # Assert NO SQL statements were executed!
        assert len(executed_statements) == 0, (
            f"Expected 0 DB queries for out-of-bounds page, got {len(executed_statements)}: {executed_statements}"
        )


@pytest.mark.asyncio
async def test_leaderboard_min_cgpa_and_podium_cutoff(client: AsyncClient):
    """Verify min_cgpa cutoff filters both /leaderboard and /leaderboard/podium."""
    branch = f"AIML_{uuid.uuid4().hex[:6].upper()}"
    s_high = await _create_test_student(
        "High CGPA",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        9.2,
    )
    s_mid = await _create_test_student(
        "Mid CGPA",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        8.3,
    )
    s_low = await _create_test_student(
        "Low CGPA",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        7.4,
    )

    resp = await client.get(f"/api/v1/leaderboard?branch={branch}&min_cgpa=8.0")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    ids = {item["id"] for item in data["items"]}
    assert str(s_high.id) in ids
    assert str(s_mid.id) in ids
    assert str(s_low.id) not in ids

    podium_resp = await client.get(
        f"/api/v1/leaderboard/podium?branch={branch}&min_cgpa=8.5"
    )
    assert podium_resp.status_code == 200
    podium = podium_resp.json()
    assert podium["rank_1"]["id"] == str(s_high.id)
    assert podium["rank_2"] is None
    assert podium["rank_3"] is None


@pytest.mark.asyncio
async def test_leaderboard_sort_by_and_sort_order(client: AsyncClient):
    """Verify sort_by and sort_order override ordering across fields."""
    branch = f"CYBER_{uuid.uuid4().hex[:6].upper()}"
    s_a = await _create_test_student(
        "Cyber Alpha",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        9.5,
        github_score=30.0,
        leetcode_score=90.0,
        innovation_score=40.0,
    )
    s_b = await _create_test_student(
        "Cyber Beta",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        7.5,
        github_score=95.0,
        leetcode_score=45.0,
        innovation_score=85.0,
    )

    # Sort by github desc -> s_b first
    resp_gh_desc = await client.get(
        f"/api/v1/leaderboard?branch={branch}&sort_by=github&sort_order=desc"
    )
    assert resp_gh_desc.status_code == 200
    items_gh_desc = resp_gh_desc.json()["items"]
    assert [it["id"] for it in items_gh_desc] == [str(s_b.id), str(s_a.id)]

    # Sort by github asc -> s_a first
    resp_gh_asc = await client.get(
        f"/api/v1/leaderboard?branch={branch}&sort_by=github&sort_order=asc"
    )
    assert resp_gh_asc.status_code == 200
    items_gh_asc = resp_gh_asc.json()["items"]
    assert [it["id"] for it in items_gh_asc] == [str(s_a.id), str(s_b.id)]

    # Sort by leetcode desc -> s_a first
    resp_lc = await client.get(
        f"/api/v1/leaderboard?branch={branch}&sort_by=leetcode&sort_order=desc"
    )
    assert resp_lc.status_code == 200
    assert [it["id"] for it in resp_lc.json()["items"]] == [str(s_a.id), str(s_b.id)]

    # Sort by cgpa asc -> s_b first
    resp_cgpa = await client.get(
        f"/api/v1/leaderboard?branch={branch}&sort_by=cgpa&sort_order=asc"
    )
    assert resp_cgpa.status_code == 200
    assert [it["id"] for it in resp_cgpa.json()["items"]] == [str(s_b.id), str(s_a.id)]

    # Sort by innovation desc -> s_b first
    resp_innov = await client.get(
        f"/api/v1/leaderboard?branch={branch}&sort_by=innovation&sort_order=desc"
    )
    assert resp_innov.status_code == 200
    assert [it["id"] for it in resp_innov.json()["items"]] == [str(s_b.id), str(s_a.id)]

    # Invalid sort_order / sort_by rejected with 422
    bad_order = await client.get(f"/api/v1/leaderboard?branch={branch}&sort_order=sideways")
    assert bad_order.status_code == 422
    bad_sort = await client.get(f"/api/v1/leaderboard?branch={branch}&sort_by=unknown")
    assert bad_sort.status_code == 422


@pytest.mark.asyncio
async def test_leaderboard_custom_weights(client: AsyncClient):
    """Verify normalized custom weights compute dimension_score and order results."""
    branch = f"WEIGHT_{uuid.uuid4().hex[:6].upper()}"
    # Coding: (90+90)/2 = 90, Academics: 6.0*10 = 60, Innovation: 20
    s_coder = await _create_test_student(
        "Coder Heavy",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        6.0,
        github_score=90.0,
        leetcode_score=90.0,
        innovation_score=20.0,
    )
    # Coding: (20+20)/2 = 20, Academics: 9.5*10 = 95, Innovation: 10
    s_scholar = await _create_test_student(
        "Scholar Heavy",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        9.5,
        github_score=20.0,
        leetcode_score=20.0,
        innovation_score=10.0,
    )

    # 80% coding, 20% academics -> Coder = 84.0, Scholar = 35.0
    resp_coding_pref = await client.get(
        f"/api/v1/leaderboard?branch={branch}&w_coding=80&w_academics=20&w_innovation=0"
    )
    assert resp_coding_pref.status_code == 200
    items = resp_coding_pref.json()["items"]
    assert len(items) == 2
    assert items[0]["id"] == str(s_coder.id)
    assert items[0]["dimension_score"] == 84.0
    assert items[1]["id"] == str(s_scholar.id)
    assert items[1]["dimension_score"] == 35.0

    # Unnormalized weights (10 coding, 40 academics => total 50) -> Scholar = 80.0, Coder = 66.0
    resp_acad_pref = await client.get(
        f"/api/v1/leaderboard?branch={branch}&w_coding=10&w_academics=40"
    )
    assert resp_acad_pref.status_code == 200
    items_acad = resp_acad_pref.json()["items"]
    assert items_acad[0]["id"] == str(s_scholar.id)
    assert items_acad[0]["dimension_score"] == 80.0
    assert items_acad[1]["id"] == str(s_coder.id)
    assert items_acad[1]["dimension_score"] == 66.0
