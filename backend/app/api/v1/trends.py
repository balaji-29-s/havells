"""
Trends API — time-series trend data.

Endpoints:
  GET /trends/{product_id}      — Get trend data for a product
  GET /trends/{product_id}/themes — Theme trend breakdown
"""
import uuid
from datetime import datetime, timedelta
from typing import List, Optional

import structlog
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.trend_metric import TrendMetric
from app.models.theme import Theme
from app.schemas.dashboard import TrendDataPoint

router = APIRouter()
logger = structlog.get_logger(__name__)


@router.get(
    "/trends/{product_id}",
    response_model=List[TrendDataPoint],
    summary="Get trend data for a product",
)
async def get_trends(
    product_id: uuid.UUID,
    days: int = Query(30, ge=7, le=365),
    db: AsyncSession = Depends(get_db),
) -> List[TrendDataPoint]:
    # Get the actual date range of available data for this product
    # Then filter to last `days` from the most recent data point
    from sqlalchemy import func as sql_func
    max_date_result = await db.execute(
        select(sql_func.max(TrendMetric.metric_date)).where(
            TrendMetric.product_id == product_id,
            TrendMetric.period == "daily",
            TrendMetric.theme_id.is_(None),
        )
    )
    max_date = max_date_result.scalar()
    if max_date is None:
        return []

    since = max_date - timedelta(days=days)

    stmt = (
        select(TrendMetric)
        .where(
            TrendMetric.product_id == product_id,
            TrendMetric.metric_date >= since,
            TrendMetric.period == "daily",
            TrendMetric.theme_id.is_(None),  # Product-level only
        )
        .order_by(TrendMetric.metric_date.asc())
    )

    result = await db.execute(stmt)
    metrics = result.scalars().all()

    return [
        TrendDataPoint(
            date=str(m.metric_date),
            review_count=m.review_count,
            complaint_count=m.complaint_count,
            avg_sentiment=m.avg_sentiment_score,
            avg_rating=m.avg_rating,
            moving_avg_7d=m.moving_avg_7d,
            is_spike=m.is_spike,
        )
        for m in metrics
    ]


@router.get(
    "/trends/{product_id}/themes",
    summary="Get per-theme trend breakdown",
)
async def get_theme_trends(
    product_id: uuid.UUID,
    days: int = Query(30, ge=7, le=90),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Theme)
        .where(
            Theme.product_id == product_id,
            Theme.trend_direction.isnot(None),
        )
        .order_by(Theme.priority_score.desc().nullslast())
        .limit(20)
    )
    result = await db.execute(stmt)
    themes = result.scalars().all()

    return [
        {
            "theme_id": str(t.id),
            "theme_name": t.name,
            "review_count": t.review_count,
            "trend_direction": t.trend_direction,
            "trend_velocity": t.trend_velocity,
            "priority": t.priority,
            "is_emerging": t.is_emerging,
            "avg_sentiment": t.avg_sentiment_score,
            "keywords": t.keywords[:5],
        }
        for t in themes
    ]
