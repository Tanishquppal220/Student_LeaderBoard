import pytest
from httpx import AsyncClient

from tests.test_admin import _create_admin_and_get_auth


@pytest.mark.asyncio
async def test_export_csv_requires_admin(client: AsyncClient):
    """Verify non-admin or unauthenticated requests are rejected on both canonical and legacy routes."""
    # Canonical route
    unauth_canonical = await client.get("/api/v1/admin/export/placements")
    assert unauth_canonical.status_code in (401, 403)

    # Legacy alias route
    unauth_legacy = await client.get("/api/v1/export/students/csv")
    assert unauth_legacy.status_code in (401, 403)


@pytest.mark.asyncio
async def test_export_admin_placements_stream(client: AsyncClient):
    """Verify admin can stream CSV export from the canonical /api/v1/admin/export/placements endpoint."""
    admin_headers = await _create_admin_and_get_auth(client)

    res = await client.get("/api/v1/admin/export/placements", headers=admin_headers)
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]
    assert "attachment; filename=" in res.headers["content-disposition"]
    assert res.headers.get("x-accel-buffering") == "no"

    content = res.text
    lines = (
        content.strip().split("\r\n")
        if "\r\n" in content
        else content.strip().split("\n")
    )
    header_line = lines[0]

    expected_columns = [
        "Rank",
        "Registration Number",
        "Full Name",
        "Email Address",
        "Program",
        "Branch",
        "Graduation Batch",
        "CGPA",
        "Composite Score",
        "GitHub Score",
        "LeetCode Score",
        "Projects Count",
        "Hackathons Count",
        "Certifications Count",
        "Internships Count",
        "Publications Count",
        "Verification Status",
    ]
    for col in expected_columns:
        assert col in header_line

    if len(lines) > 1:
        first_row = lines[1].split(",")
        assert first_row[0] == "1"


@pytest.mark.asyncio
async def test_export_students_csv_legacy_alias_stream(client: AsyncClient):
    """Verify legacy /api/v1/export/students/csv route streams identically for backward compatibility."""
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
    assert "Rank" in lines[0]
    assert "Registration Number" in lines[0]


@pytest.mark.asyncio
async def test_export_students_csv_with_filters(client: AsyncClient):
    """Verify export applies cohort and threshold filtering on the canonical endpoint."""
    admin_headers = await _create_admin_and_get_auth(client)

    params = {
        "branch": "Computer Science & Engineering (CSE)",
        "batch": 2026,
        "min_cgpa": 8.0,
        "verified_only": True,
    }
    res = await client.get(
        "/api/v1/admin/export/placements", headers=admin_headers, params=params
    )
    assert res.status_code == 200
    assert "text/csv" in res.headers["content-type"]

    content = res.text
    lines = (
        content.strip().split("\r\n")
        if "\r\n" in content
        else content.strip().split("\n")
    )
    # Header check
    assert "Rank" in lines[0]

    # If rows exist, ensure they meet criteria
    for row in lines[1:]:
        if not row.strip():
            continue
        cols = row.split(",")
        # CGPA is index 7
        cgpa_val = float(cols[7])
        assert cgpa_val >= 8.0
        # Verification Status is index 16
        assert cols[16] == "Verified"
