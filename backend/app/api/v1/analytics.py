from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.schemas.analytics import (
    AnalyticsDashboardResponse,
    AnalyticsOverviewResponse,
    BatchTrendItem,
    BranchComparisonItem,
    ScoreDistributionItem,
)
from app.services.analytics import (
    get_analytics_overview,
    get_batch_trends,
    get_branch_comparisons,
    get_full_analytics_dashboard,
    get_score_distribution,
)

router = APIRouter(
    prefix="/analytics",
    tags=["Institutional Analytics"],
    dependencies=[Depends(get_current_user)],
)


@router.get(
    "/dashboard",
    response_model=AnalyticsDashboardResponse,
    summary="Get complete institutional analytics dashboard package",
)
async def get_analytics_dashboard_endpoint(
    db: AsyncSession = Depends(get_db),
):
    """Retrieve all institutional metrics, branch comparisons, batch trends, and score distributions."""
    return await get_full_analytics_dashboard(db)


@router.get(
    "/overview",
    response_model=AnalyticsOverviewResponse,
    summary="Get high-level institutional leaderboard KPIs",
)
async def get_overview_endpoint(
    db: AsyncSession = Depends(get_db),
):
    """Retrieve total students, verified count, average CGPA, and platform adoption."""
    return await get_analytics_overview(db)


@router.get(
    "/branches",
    response_model=List[BranchComparisonItem],
    summary="Get comparative rankings and averages by academic branch",
)
async def get_branch_comparisons_endpoint(
    db: AsyncSession = Depends(get_db),
):
    """Retrieve branch-by-branch student counts and score breakdowns."""
    return await get_branch_comparisons(db)


@router.get(
    "/batches",
    response_model=List[BatchTrendItem],
    summary="Get performance progression trends across graduation batches",
)
async def get_batch_trends_endpoint(
    db: AsyncSession = Depends(get_db),
):
    """Retrieve average scores and top scores grouped by batch year."""
    return await get_batch_trends(db)


@router.get(
    "/distribution",
    response_model=List[ScoreDistributionItem],
    summary="Get student score distribution histogram across 5 brackets",
)
async def get_score_distribution_endpoint(
    db: AsyncSession = Depends(get_db),
):
    """Retrieve count and percentages across score brackets (<40, 40-59, 60-74, 75-89, 90-100)."""
    return await get_score_distribution(db)
