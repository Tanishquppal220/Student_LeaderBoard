from typing import List

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import StudentProfile
from app.schemas.analytics import (
    AnalyticsDashboardResponse,
    AnalyticsOverviewResponse,
    BatchTrendItem,
    BranchComparisonItem,
    DimensionAverageItem,
    ScoreDistributionItem,
)


async def get_analytics_overview(db: AsyncSession) -> AnalyticsOverviewResponse:
    """Compute high-level university leaderboard KPIs."""
    stmt = select(
        func.count(StudentProfile.id).label("total"),
        func.count(
            case((StudentProfile.is_verified.is_(True), 1), else_=None)
        ).label("verified"),
        func.avg(
            case(
                (StudentProfile.is_verified.is_(True), StudentProfile.composite_score),
                else_=None,
            )
        ).label("avg_composite"),
        func.max(
            case(
                (StudentProfile.is_verified.is_(True), StudentProfile.composite_score),
                else_=None,
            )
        ).label("max_composite"),
        func.avg(StudentProfile.cgpa).label("avg_cgpa"),
        func.count(
            case((StudentProfile.github_username.isnot(None), 1), else_=None)
        ).label("gh_count"),
        func.count(
            case((StudentProfile.leetcode_username.isnot(None), 1), else_=None)
        ).label("lc_count"),
    )
    res = await db.execute(stmt)
    row = res.one()

    total = int(row.total or 0)
    verified = int(row.verified or 0)
    unverified = max(0, total - verified)
    pct = round((verified / total * 100.0), 1) if total > 0 else 0.0

    return AnalyticsOverviewResponse(
        total_students=total,
        verified_students=verified,
        unverified_students=unverified,
        verified_percentage=pct,
        average_composite_score=round(float(row.avg_composite or 0.0), 2),
        top_composite_score=round(float(row.max_composite or 0.0), 2),
        average_cgpa=round(float(row.avg_cgpa or 0.0), 2),
        total_github_connected=int(row.gh_count or 0),
        total_leetcode_connected=int(row.lc_count or 0),
    )


async def get_branch_comparisons(
    db: AsyncSession,
) -> List[BranchComparisonItem]:
    """Calculate comparative averages across branches."""
    stmt = (
        select(
            StudentProfile.branch,
            func.count(StudentProfile.id).label("count"),
            func.avg(StudentProfile.composite_score).label("avg_composite"),
            func.avg(StudentProfile.cgpa).label("avg_cgpa"),
            func.avg(StudentProfile.github_score).label("avg_github"),
            func.avg(StudentProfile.leetcode_score).label("avg_leetcode"),
            func.max(StudentProfile.composite_score).label("top_score"),
        )
        .where(StudentProfile.is_verified.is_(True))
        .group_by(StudentProfile.branch)
        .order_by(func.avg(StudentProfile.composite_score).desc())
    )
    res = await db.execute(stmt)
    rows = res.all()

    return [
        BranchComparisonItem(
            branch=r.branch,
            student_count=int(r.count or 0),
            avg_composite_score=round(float(r.avg_composite or 0.0), 2),
            avg_cgpa=round(float(r.avg_cgpa or 0.0), 2),
            avg_github_score=round(float(r.avg_github or 0.0), 2),
            avg_leetcode_score=round(float(r.avg_leetcode or 0.0), 2),
            top_score=round(float(r.top_score or 0.0), 2),
        )
        for r in rows
        if r.branch
    ]


async def get_batch_trends(db: AsyncSession) -> List[BatchTrendItem]:
    """Calculate average performance trends across graduation batches."""
    stmt = (
        select(
            StudentProfile.batch,
            func.count(StudentProfile.id).label("count"),
            func.avg(StudentProfile.composite_score).label("avg_composite"),
            func.avg(StudentProfile.cgpa).label("avg_cgpa"),
            func.max(StudentProfile.composite_score).label("top_score"),
        )
        .where(StudentProfile.is_verified.is_(True))
        .group_by(StudentProfile.batch)
        .order_by(StudentProfile.batch.asc())
    )
    res = await db.execute(stmt)
    rows = res.all()

    return [
        BatchTrendItem(
            batch=int(r.batch),
            student_count=int(r.count or 0),
            avg_composite_score=round(float(r.avg_composite or 0.0), 2),
            avg_cgpa=round(float(r.avg_cgpa or 0.0), 2),
            top_score=round(float(r.top_score or 0.0), 2),
        )
        for r in rows
        if r.batch
    ]


async def get_score_distribution(
    db: AsyncSession,
) -> List[ScoreDistributionItem]:
    """Compute student count and percentage across 5 score brackets."""
    stmt = select(
        func.count(StudentProfile.id).label("total"),
        func.count(
            case((StudentProfile.composite_score < 40.0, 1), else_=None)
        ).label("b_under_40"),
        func.count(
            case(
                (
                    (StudentProfile.composite_score >= 40.0)
                    & (StudentProfile.composite_score < 60.0),
                    1,
                ),
                else_=None,
            )
        ).label("b_40_59"),
        func.count(
            case(
                (
                    (StudentProfile.composite_score >= 60.0)
                    & (StudentProfile.composite_score < 75.0),
                    1,
                ),
                else_=None,
            )
        ).label("b_60_74"),
        func.count(
            case(
                (
                    (StudentProfile.composite_score >= 75.0)
                    & (StudentProfile.composite_score < 90.0),
                    1,
                ),
                else_=None,
            )
        ).label("b_75_89"),
        func.count(
            case((StudentProfile.composite_score >= 90.0, 1), else_=None)
        ).label("b_90_100"),
    ).where(StudentProfile.is_verified.is_(True))

    res = await db.execute(stmt)
    row = res.one()

    total = int(row.total or 0)

    brackets = [
        ("< 40", "Foundational (< 40 pts)", int(row.b_under_40 or 0)),
        ("40-59", "Developing (40 - 59 pts)", int(row.b_40_59 or 0)),
        ("60-74", "Proficient (60 - 74 pts)", int(row.b_60_74 or 0)),
        ("75-89", "Distinguished (75 - 89 pts)", int(row.b_75_89 or 0)),
        ("90-100", "Exceptional (90 - 100 pts)", int(row.b_90_100 or 0)),
    ]

    return [
        ScoreDistributionItem(
            bracket=b[0],
            label=b[1],
            student_count=b[2],
            percentage=round((b[2] / total * 100.0), 1) if total > 0 else 0.0,
        )
        for b in brackets
    ]


async def get_dimension_averages(
    db: AsyncSession,
) -> List[DimensionAverageItem]:
    """Calculate institutional averages for the major dimensions."""
    stmt = select(
        func.avg(StudentProfile.composite_score).label("composite"),
        func.avg(StudentProfile.cgpa).label("cgpa"),
        func.avg(StudentProfile.github_score).label("github"),
        func.avg(StudentProfile.leetcode_score).label("leetcode"),
    ).where(StudentProfile.is_verified.is_(True))

    res = await db.execute(stmt)
    row = res.one()

    gh = float(row.github or 0.0)
    lc = float(row.leetcode or 0.0)
    coding = (gh + lc) / 2.0
    academics = float(row.cgpa or 0.0) * 10.0

    return [
        DimensionAverageItem(
            dimension="overall",
            label="Overall Composite",
            average_score=round(float(row.composite or 0.0), 2),
        ),
        DimensionAverageItem(
            dimension="coding",
            label="Coding & Problem Solving",
            average_score=round(coding, 2),
        ),
        DimensionAverageItem(
            dimension="academics",
            label="Academic Excellence (CGPA x10)",
            average_score=round(academics, 2),
        ),
        DimensionAverageItem(
            dimension="github",
            label="GitHub Engineering",
            average_score=round(gh, 2),
        ),
        DimensionAverageItem(
            dimension="leetcode",
            label="LeetCode Algorithmic Solves",
            average_score=round(lc, 2),
        ),
    ]


async def get_full_analytics_dashboard(
    db: AsyncSession,
) -> AnalyticsDashboardResponse:
    """Retrieve full aggregated institutional analytics package."""
    overview = await get_analytics_overview(db)
    branches = await get_branch_comparisons(db)
    batches = await get_batch_trends(db)
    distribution = await get_score_distribution(db)
    dimensions = await get_dimension_averages(db)

    return AnalyticsDashboardResponse(
        overview=overview,
        branches=branches,
        batches=batches,
        distribution=distribution,
        dimensions=dimensions,
    )
