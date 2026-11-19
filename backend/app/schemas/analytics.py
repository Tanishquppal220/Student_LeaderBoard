from typing import List

from pydantic import BaseModel


class AnalyticsOverviewResponse(BaseModel):
    total_students: int
    verified_students: int
    unverified_students: int
    verified_percentage: float
    average_composite_score: float
    top_composite_score: float
    average_cgpa: float
    total_github_connected: int
    total_leetcode_connected: int


class BranchComparisonItem(BaseModel):
    branch: str
    student_count: int
    avg_composite_score: float
    avg_cgpa: float
    avg_github_score: float
    avg_leetcode_score: float
    top_score: float


class BatchTrendItem(BaseModel):
    batch: int
    student_count: int
    avg_composite_score: float
    avg_cgpa: float
    top_score: float


class ScoreDistributionItem(BaseModel):
    bracket: str
    label: str
    student_count: int
    percentage: float


class DimensionAverageItem(BaseModel):
    dimension: str
    label: str
    average_score: float


class AnalyticsDashboardResponse(BaseModel):
    overview: AnalyticsOverviewResponse
    branches: List[BranchComparisonItem]
    batches: List[BatchTrendItem]
    distribution: List[ScoreDistributionItem]
    dimensions: List[DimensionAverageItem]
