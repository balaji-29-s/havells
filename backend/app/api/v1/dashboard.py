"""
Dashboard API — aggregated metrics for the frontend.

Endpoints:
  GET /dashboard/overview
  GET /dashboard/products
  GET /dashboard/priority-issues
"""
import uuid
from typing import List, Optional

import structlog
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func as sql_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.redis_client import get_redis_client, CacheService
from app.config import get_settings
from app.models.product import Product
from app.models.review import Review, ReviewStatus
from app.models.theme import Theme
from app.models.recommendation import Recommendation
from app.schemas.dashboard import (
    DashboardOverview, ProductHealthCard, PriorityIssueRanking, ThemeDistribution
)

router = APIRouter()
settings = get_settings()
logger = structlog.get_logger(__name__)


@router.get(
    "/dashboard/overview",
    response_model=DashboardOverview,
    summary="Get dashboard overview metrics",
)
async def get_dashboard_overview(
    db: AsyncSession = Depends(get_db),
) -> DashboardOverview:
    redis = await get_redis_client()
    cache = CacheService(redis)

    cached = await cache.get("dashboard:overview")
    if cached:
        return DashboardOverview(**cached)

    # Total reviews
    total_reviews_result = await db.execute(
        select(sql_func.count(Review.id)).where(
            Review.status == ReviewStatus.PROCESSED, Review.is_spam == False
        )
    )
    total_reviews = total_reviews_result.scalar() or 0

    # Total products
    total_products_result = await db.execute(select(sql_func.count(Product.id)))
    total_products = total_products_result.scalar() or 0

    # Avg health score
    health_result = await db.execute(select(sql_func.avg(Product.health_score)))
    avg_health = health_result.scalar()

    # Avg rating
    rating_result = await db.execute(
        select(sql_func.avg(Review.rating)).where(
            Review.status == ReviewStatus.PROCESSED, Review.is_spam == False
        )
    )
    avg_rating = rating_result.scalar()

    # Critical issues
    critical_result = await db.execute(
        select(sql_func.count(Theme.id)).where(Theme.priority == "critical")
    )
    critical_count = critical_result.scalar() or 0

    # Emerging issues
    emerging_result = await db.execute(
        select(sql_func.count(Theme.id)).where(Theme.is_emerging == True)
    )
    emerging_count = emerging_result.scalar() or 0

    # Resolved issues
    resolved_result = await db.execute(
        select(sql_func.count(Theme.id)).where(Theme.is_resolved == True)
    )
    resolved_count = resolved_result.scalar() or 0

    # Top products by health
    products_stmt = select(Product).order_by(Product.health_score.desc().nullslast()).limit(5)
    products_result = await db.execute(products_stmt)
    top_products_db = products_result.scalars().all()
    top_products = [_to_health_card(p) for p in top_products_db]

    # Recent critical themes
    critical_themes_stmt = (
        select(Theme)
        .where(Theme.priority.in_(["critical", "high"]))
        .order_by(Theme.priority_score.desc().nullslast())
        .limit(5)
    )
    critical_themes_result = await db.execute(critical_themes_stmt)
    critical_themes = [
        ThemeDistribution(
            theme_name=t.name,
            review_count=t.review_count,
            percentage=0.0,
            priority=t.priority,
            avg_sentiment=t.avg_sentiment_score,
            trend_direction=t.trend_direction,
        )
        for t in critical_themes_result.scalars().all()
    ]

    overview = DashboardOverview(
        total_reviews=total_reviews,
        total_products=total_products,
        avg_health_score=float(avg_health) if avg_health else None,
        critical_issues=critical_count,
        emerging_issues=emerging_count,
        resolved_issues=resolved_count,
        reviews_today=0,
        avg_rating=float(avg_rating) if avg_rating else None,
        top_products=top_products,
        recent_critical_themes=critical_themes,
        system_status="operational",
    )

    await cache.set("dashboard:overview", overview.model_dump(), settings.redis_dashboard_ttl)
    return overview


@router.get(
    "/dashboard/products",
    response_model=List[ProductHealthCard],
    summary="Get all product health cards",
)
async def get_product_health(
    category: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
) -> List[ProductHealthCard]:
    stmt = select(Product)
    if category:
        stmt = stmt.where(Product.category == category)
    stmt = stmt.order_by(Product.health_score.desc().nullslast())

    result = await db.execute(stmt)
    products = result.scalars().all()
    return [_to_health_card(p) for p in products]


@router.get(
    "/dashboard/priority-issues",
    response_model=List[PriorityIssueRanking],
    summary="Get issues ranked by business priority",
)
async def get_priority_issues(
    limit: int = Query(20, ge=1, le=100),
    product_id: Optional[uuid.UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
) -> List[PriorityIssueRanking]:
    stmt = (
        select(Theme, Product)
        .join(Product, Theme.product_id == Product.id)
        .where(Theme.priority_score.isnot(None))
    )
    if product_id:
        stmt = stmt.where(Theme.product_id == product_id)

    stmt = stmt.order_by(Theme.priority_score.desc()).limit(limit)

    result = await db.execute(stmt)
    rows = result.all()

    rankings = []
    for rank, (theme, product) in enumerate(rows, 1):
        rankings.append(PriorityIssueRanking(
            rank=rank,
            theme_id=str(theme.id),
            theme_name=theme.name,
            product_name=product.name,
            priority=theme.priority or "low",
            priority_score=theme.priority_score or 0.0,
            review_count=theme.review_count,
            trend_direction=theme.trend_direction,
            avg_sentiment=theme.avg_sentiment_score,
            recommendation=None,
        ))

    return rankings


def _to_health_card(p: Product) -> ProductHealthCard:
    return ProductHealthCard(
        product_id=str(p.id),
        product_name=p.name,
        category=p.category,
        health_score=p.health_score,
        avg_rating=p.avg_rating,
        review_count=p.review_count,
        critical_issue_count=p.critical_issue_count,
        trend_direction=None,
        top_issue=None,
    )
