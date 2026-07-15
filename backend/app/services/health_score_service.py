"""
Product Health Score Service
Computes and persists the Product.health_score after each pipeline run.

Health Score Formula (0–100):
  score = 100
        - (critical_penalty × critical_count)
        - (high_penalty    × high_count)
        - (medium_penalty  × medium_count)
        + (rating_bonus    × avg_rating_normalized)
        - (trend_penalty   if rising_issues)
        + (recency_bonus   if declining_issues)

Clamped to [0, 100].
"""
from typing import Optional

import structlog
from sqlalchemy import select, func as sql_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product
from app.models.theme import Theme
from app.models.review import Review, ReviewStatus

logger = structlog.get_logger(__name__)

# Scoring constants
CRITICAL_PENALTY = 15.0
HIGH_PENALTY = 8.0
MEDIUM_PENALTY = 3.0
RATING_WEIGHT = 20.0          # Max bonus from rating
TREND_PENALTY = 5.0           # Penalty for rising issues
RECENCY_BONUS = 3.0           # Bonus for declining issues


async def recompute_product_health(db: AsyncSession, product_id: str) -> Optional[float]:
    """
    Recompute health score for a product and persist it.
    Called at the end of each pipeline run.
    Returns the new health score.
    """
    # Fetch product
    stmt = select(Product).where(Product.id == product_id)
    result = await db.execute(stmt)
    product = result.scalar_one_or_none()
    if not product:
        logger.warning("health_score.product_not_found", product_id=product_id)
        return None

    # Fetch themes with priorities
    theme_stmt = select(Theme).where(Theme.product_id == product_id)
    theme_result = await db.execute(theme_stmt)
    themes = theme_result.scalars().all()

    critical_count = sum(1 for t in themes if t.priority == "critical")
    high_count = sum(1 for t in themes if t.priority == "high")
    medium_count = sum(1 for t in themes if t.priority == "medium")

    # Rising issues = penalty, declining = bonus
    rising_count = sum(1 for t in themes if t.trend_direction == "rising")
    declining_count = sum(1 for t in themes if t.trend_direction == "declining")

    # Average rating
    rating_stmt = select(sql_func.avg(Review.rating)).where(
        Review.product_id == product_id,
        Review.status == ReviewStatus.PROCESSED,
        Review.is_spam == False,
    )
    rating_result = await db.execute(rating_stmt)
    avg_rating = rating_result.scalar() or 3.0  # Default to mid

    # Review count
    count_stmt = select(sql_func.count(Review.id)).where(
        Review.product_id == product_id,
        Review.status == ReviewStatus.PROCESSED,
        Review.is_spam == False,
    )
    count_result = await db.execute(count_stmt)
    review_count = count_result.scalar() or 0

    # Compute score
    score = 100.0
    score -= critical_count * CRITICAL_PENALTY
    score -= high_count * HIGH_PENALTY
    score -= medium_count * MEDIUM_PENALTY
    score -= rising_count * TREND_PENALTY
    score += declining_count * RECENCY_BONUS

    # Rating bonus: 5-star = +20, 1-star = 0
    rating_normalized = (avg_rating - 1.0) / 4.0   # 0.0 to 1.0
    score += rating_normalized * RATING_WEIGHT

    # Clamp
    score = max(0.0, min(100.0, score))

    # Persist
    product.health_score = round(score, 1)
    product.avg_rating = float(avg_rating)
    product.review_count = review_count
    product.critical_issue_count = critical_count

    await db.flush()

    logger.info(
        "health_score.computed",
        product_id=product_id,
        score=score,
        critical=critical_count,
        high=high_count,
    )

    return score
