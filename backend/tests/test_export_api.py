import csv
import io
import uuid

import pytest
from httpx import AsyncClient

from tests.test_admin import _create_admin_and_get_auth
from tests.test_leaderboard_api import _create_test_student


@pytest.mark.asyncio
async def test_export_csv_requires_admin(client: AsyncClient):
    """Verify non-admin or unauthenticated requests are rejected."""
    unauth_res = await client.get("/api/v1/export/students/csv")
    assert unauth_res.status_code in (401, 403)


@pytest.mark.asyncio
async def test_export_students_csv_stream(client: AsyncClient):
    """Verify admin can stream CSV export with placement columns."""
    admin_headers = await _create_admin_and_get_auth(client)

    res = await client.get("/api/v1/export/students/csv", headers=admin_headers)
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "attachment; filename=" in res.headers["content-disposition"]

    content = res.text
    lines = (
        content.strip().split("\r\n")
        if "\r\n" in content
        else content.strip().split("\n")
    )
    header_line = lines[0]

    assert "Rank" in header_line
    assert "Registration Number" in header_line
    assert "Full Name" in header_line
    assert "Email Address" in header_line
    assert "Composite Score" in header_line
    assert "CGPA" in header_line


@pytest.mark.asyncio
async def test_export_students_csv_with_filters(client: AsyncClient):
    """Verify export applies cohort and threshold filtering."""
    admin_headers = await _create_admin_and_get_auth(client)

    params = {
        "branch": "Computer Science & Engineering (CSE)",
        "batch": 2026,
        "min_cgpa": 8.0,
        "verified_only": True,
    }
    res = await client.get(
        "/api/v1/export/students/csv", headers=admin_headers, params=params
    )
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]


@pytest.mark.asyncio
async def test_export_students_csv_sort_by_limit_and_case_insensitive_branch(
    client: AsyncClient,
):
    """Verify CSV export supports sort_by, Top-N limit, and case-insensitive branch matching."""
    admin_headers = await _create_admin_and_get_auth(client)
    branch = f"AI & ML {uuid.uuid4().hex[:6].upper()}"

    s1 = await _create_test_student(
        "Top GitHub",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        8.2,
        github_score=96.0,
        leetcode_score=50.0,
        innovation_score=40.0,
    )
    s2 = await _create_test_student(
        "Top CGPA",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        9.8,
        github_score=20.0,
        leetcode_score=30.0,
        innovation_score=25.0,
    )
    s3 = await _create_test_student(
        "Top CodingAvg",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        8.6,
        github_score=85.0,
        leetcode_score=95.0,
        innovation_score=90.0,
    )

    # 1. Case-insensitive branch + sort_by=github + limit=2
    res_gh = await client.get(
        "/api/v1/export/students/csv",
        headers=admin_headers,
        params={"branch": branch.lower(), "sort_by": "github", "limit": 2},
    )
    assert res_gh.status_code == 200
    rows_gh = list(csv.DictReader(io.StringIO(res_gh.text)))
    assert len(rows_gh) == 2
    assert [r["Full Name"] for r in rows_gh] == [s1.name, s3.name]
    assert [r["Rank"] for r in rows_gh] == ["1", "2"]

    # 2. sort_by=coding + limit=1 -> s3 has (85+95)/2 = 90 vs s1 (96+50)/2 = 73
    res_coding = await client.get(
        "/api/v1/export/students/csv",
        headers=admin_headers,
        params={"branch": branch, "sort_by": "coding", "limit": 1},
    )
    assert res_coding.status_code == 200
    rows_coding = list(csv.DictReader(io.StringIO(res_coding.text)))
    assert len(rows_coding) == 1
    assert rows_coding[0]["Full Name"] == s3.name

    # 3. sort_by=cgpa -> s2 (9.8) first
    res_cgpa = await client.get(
        "/api/v1/export/students/csv",
        headers=admin_headers,
        params={"branch": branch, "sort_by": "cgpa"},
    )
    assert res_cgpa.status_code == 200
    rows_cgpa = list(csv.DictReader(io.StringIO(res_cgpa.text)))
    assert len(rows_cgpa) == 3
    assert rows_cgpa[0]["Full Name"] == s2.name

    # 4. Invalid limit or sort_by returns 422
    bad_limit = await client.get(
        "/api/v1/export/students/csv",
        headers=admin_headers,
        params={"limit": 501},
    )
    assert bad_limit.status_code == 422
    bad_sort = await client.get(
        "/api/v1/export/students/csv",
        headers=admin_headers,
        params={"sort_by": "invalid_field"},
    )
    assert bad_sort.status_code == 422


@pytest.mark.asyncio
async def test_export_students_csv_neutralizes_formula_injection(client: AsyncClient):
    """Verify formula-like student cells are prefixed with a single quote in CSV output."""
    admin_headers = await _create_admin_and_get_auth(client)
    branch = f"CSV-Sec-{uuid.uuid4().hex[:6]}"
    await _create_test_student(
        "=CMD('calc')",
        f"2026{int(uuid.uuid4().int % 100000):05d}",
        "BTech",
        branch,
        2026,
        9.0,
    )

    res = await client.get(
        "/api/v1/export/students/csv",
        headers=admin_headers,
        params={"branch": branch},
    )
    assert res.status_code == 200
    rows = list(csv.DictReader(io.StringIO(res.text)))
    assert len(rows) == 1
    assert rows[0]["Full Name"].startswith("'=CMD(")
