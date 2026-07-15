"""Pydantic schemas for dashboard data."""
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid

from pydantic import BaseModel


class ProductHealthCard(BaseModel):
    product_id: str
    product_name: str
    category: str
    health_score: Optional[float]
    avg_rating: Optional[float]
    review_count: int
    critical_issue_count: int
    trend_direction: Optional[str]
    top_issue: Optional[str]


class ThemeDistribution(BaseModel):
    theme_name: str
    review_count: int
    percentage: float
    priority: Optional[str]
    avg_sentiment: Optional[float]
    trend_direction: Optional[str]


class AspectSentimentBreakdown(BaseModel):
    aspect_name: str
    sentiment: str
    sentiment_score: float
    positive_count: int
    negative_count: int
    neutral_count: int
    total_mentions: int
    confidence: float


class TrendDataPoint(BaseModel):
    date: str
    review_count: int
    complaint_count: int
    avg_sentiment: Optional[float]
    avg_rating: Optional[float]
    moving_avg_7d: Optional[float]
    is_spike: bool


class DashboardOverview(BaseModel):
    total_reviews: int
    total_products: int
    avg_health_score: Optional[float]
    critical_issues: int
    emerging_issues: int
    resolved_issues: int
    reviews_today: int
    avg_rating: Optional[float]
    top_products: List[ProductHealthCard]
    recent_critical_themes: List[ThemeDistribution]
    system_status: str


class PriorityIssueRanking(BaseModel):
    rank: int
    theme_id: str
    theme_name: str
    product_name: str
    priority: str
    priority_score: float
    review_count: int
    trend_direction: Optional[str]
    avg_sentiment: Optional[float]
    recommendation: Optional[str]
