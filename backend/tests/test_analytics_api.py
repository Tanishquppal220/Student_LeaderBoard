import pytest
from httpx import AsyncClient

from tests.test_admin import _create_admin_and_get_auth


@pytest.mark.asyncio
async def test_analytics_dashboard_endpoint(client: AsyncClient):
    """Verify full analytics dashboard endpoint returns aggregated sections."""
    admin_headers = await _create_admin_and_get_auth(client)

    res = await client.get("/api/v1/analytics/dashboard", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()

    assert "overview" in data
    assert "branches" in data
    assert "batches" in data
    assert "distribution" in data
    assert "dimensions" in data

    assert data["overview"]["total_students"] >= 0
    assert len(data["distribution"]) == 5
    assert len(data["dimensions"]) == 5


@pytest.mark.asyncio
async def test_analytics_overview_and_distribution(client: AsyncClient):
    """Verify individual analytics endpoints for overview and distribution."""
    admin_headers = await _create_admin_and_get_auth(client)

    ov_res = await client.get("/api/v1/analytics/overview", headers=admin_headers)
    assert ov_res.status_code == 200
    ov_data = ov_res.json()
    assert "total_students" in ov_data
    assert "verified_percentage" in ov_data

    dist_res = await client.get("/api/v1/analytics/distribution", headers=admin_headers)
    assert dist_res.status_code == 200
    dist_data = dist_res.json()
    assert isinstance(dist_data, list)
    assert len(dist_data) == 5
