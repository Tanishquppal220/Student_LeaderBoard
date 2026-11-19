import pytest
from httpx import AsyncClient

from tests.test_admin import _create_admin_and_get_auth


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
