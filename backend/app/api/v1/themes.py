"""
Themes API — theme discovery and analytics.

Endpoints:
  GET /themes/{product_id}         — All themes for a product
  GET /themes/{product_id}/aspects — Aspect sentiment breakdown
"""
import uuid
from typing import List, Optional

import structlog
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.theme import Theme
from app.models.aspect import Aspect
from app.schemas.dashboard import ThemeDistribution, AspectSentimentBreakdown

router = APIRouter()
logger = structlog.get_logger(__name__)


@router.get(
    "/themes/{product_id}",
    response_model=List[ThemeDistribution],
    summary="Get all themes for a product",
)
async def get_themes(
    product_id: uuid.UUID,
    priority: Optional[str] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> List[ThemeDistribution]:
    stmt = select(Theme).where(Theme.product_id == product_id)
    if priority:
        stmt = stmt.where(Theme.priority == priority)
    stmt = stmt.order_by(Theme.review_count.desc()).limit(limit)

    result = await db.execute(stmt)
    themes = result.scalars().all()

    # Calculate total for percentage
    total = sum(t.review_count for t in themes) or 1

    return [
        ThemeDistribution(
            theme_name=t.name,
            review_count=t.review_count,
            percentage=round(t.review_count / total * 100, 1),
            priority=t.priority,
            avg_sentiment=t.avg_sentiment_score,
            trend_direction=t.trend_direction,
        )
        for t in themes
    ]


@router.get(
    "/themes/{product_id}/aspects",
    response_model=List[AspectSentimentBreakdown],
    summary="Get aspect sentiment breakdown for a product",
)
async def get_aspects(
    product_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> List[AspectSentimentBreakdown]:
    stmt = (
        select(Aspect)
        .where(Aspect.product_id == product_id)
        .order_by(Aspect.total_mentions.desc())
    )
    result = await db.execute(stmt)
    aspects = result.scalars().all()

    return [
        AspectSentimentBreakdown(
            aspect_name=a.aspect_name,
            sentiment=a.sentiment,
            sentiment_score=a.sentiment_score,
            positive_count=a.positive_count,
            negative_count=a.negative_count,
            neutral_count=a.neutral_count,
            total_mentions=a.total_mentions,
            confidence=a.confidence,
        )
        for a in aspects
    ]
