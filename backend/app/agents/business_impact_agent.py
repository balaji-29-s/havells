"""
Business Impact Agent
Responsibility: Compute Priority Score and classify issues as Critical/High/Medium/Low.

Priority Score Formula:
  score = (
      w_freq   × normalized_frequency
    + w_trend  × trend_growth_score
    + w_rating × rating_impact_score
    + w_conf   × confidence
    + w_rec    × recency_score
  )

Output:
  Critical: score ≥ 0.75
  High:     score ≥ 0.50
  Medium:   score ≥ 0.25
  Low:      score < 0.25
"""
from datetime import datetime, timedelta
from typing import Any, List, Optional

import numpy as np
import structlog
from sqlalchemy import select, func as sql_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.config import get_settings
from app.models.review import Review, ReviewStatus
from app.models.theme import Theme
from app.models.trend_metric import TrendMetric
from app.models.recommendation import RecommendationPriority

settings = get_settings()
logger = structlog.get_logger(__name__)

# Priority scoring weights — must sum to 1.0
WEIGHT_FREQUENCY = 0.30
WEIGHT_TREND = 0.25
WEIGHT_RATING_IMPACT = 0.20
WEIGHT_CONFIDENCE = 0.15
WEIGHT_RECENCY = 0.10


class BusinessImpactAgent(BaseAgent):
    """
    Scores each theme by business impact and classifies priority.
    Updates Theme.priority and Theme.priority_score.
    """

    agent_name = "business_impact_agent"

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Compute business impact for all themes of a product.
        input_data: {"product_id": str}
        """
        product_id = input_data.get("product_id")
        log = self.logger.bind(trace_id=trace_id, product_id=product_id)

        # Fetch all themes
        stmt = select(Theme).where(Theme.product_id == product_id)
        result = await self.db.execute(stmt)
        themes: List[Theme] = result.scalars().all()

        if not themes:
            return {"themes_scored": 0}

        # Fetch total review count for this product (for normalization)
        total_stmt = select(sql_func.count(Review.id)).where(
            Review.product_id == product_id,
            Review.status == ReviewStatus.PROCESSED,
        )
        total_result = await self.db.execute(total_stmt)
        total_reviews = total_result.scalar() or 1

        # Max review count across themes (for relative frequency)
        max_theme_reviews = max((t.review_count for t in themes if t.review_count), default=1) or 1

        scored_themes = []
        for theme in themes:
            score = await self._compute_priority_score(
                theme=theme,
                total_reviews=total_reviews,
                max_theme_reviews=max_theme_reviews,
                product_id=product_id,
            )
            priority = self._score_to_priority(score)

            theme.priority_score = round(score, 4)
            theme.priority = priority

            scored_themes.append({
                "theme_id": str(theme.id),
                "theme_name": theme.name,
                "priority": priority,
                "priority_score": round(score, 4),
            })

            log.debug("impact.scored", theme=theme.name, score=score, priority=priority)

        await self.db.flush()
        log.info("impact_agent.complete", themes_scored=len(themes))

        return {
            "themes_scored": len(themes),
            "critical_count": sum(1 for t in scored_themes if t["priority"] == "critical"),
            "high_count": sum(1 for t in scored_themes if t["priority"] == "high"),
            "themes": scored_themes,
        }

    async def _compute_priority_score(
        self,
        theme: Theme,
        total_reviews: int,
        max_theme_reviews: int,
        product_id: str,
    ) -> float:
        """Compute weighted priority score for a theme."""

        # 1. Frequency score — how common is this issue?
        freq_score = theme.review_count / max_theme_reviews

        # 2. Trend growth score — is it getting worse?
        trend_score = self._trend_to_score(theme.trend_direction, theme.trend_velocity)

        # 3. Rating impact score — how much does it hurt ratings?
        rating_impact = self._rating_impact_score(theme.avg_sentiment_score)

        # 4. Confidence — how reliable is the theme?
        confidence = theme.confidence or 0.5

        # 5. Recency score — how recent is this issue?
        recency = await self._recency_score(theme, product_id)

        score = (
            WEIGHT_FREQUENCY * freq_score
            + WEIGHT_TREND * trend_score
            + WEIGHT_RATING_IMPACT * rating_impact
            + WEIGHT_CONFIDENCE * confidence
            + WEIGHT_RECENCY * recency
        )

        return float(np.clip(score, 0.0, 1.0))

    def _trend_to_score(self, direction: Optional[str], velocity: Optional[float]) -> float:
        """Convert trend direction to 0–1 score (higher = worse trend = higher priority)."""
        if direction == "rising":
            # Rising issues need urgent attention
            vel = abs(velocity) if velocity else 0.5
            return min(0.5 + vel, 1.0)
        elif direction == "declining":
            return max(0.1, 0.3 - abs(velocity or 0))
        return 0.3  # stable

    def _rating_impact_score(self, avg_sentiment: Optional[float]) -> float:
        """
        Convert sentiment score to impact score.
        Very negative sentiment → high impact (closer to 1.0).
        """
        if avg_sentiment is None:
            return 0.3
        # sentiment range: -1.0 to 1.0 → impact: 1.0 to 0.0
        return float(np.clip((1.0 - avg_sentiment) / 2.0, 0.0, 1.0))

    async def _recency_score(self, theme: Theme, product_id: str) -> float:
        """
        Score based on how recently this theme appeared.
        Issues in the last 30 days → higher recency score.
        """
        if not theme.last_seen_at:
            return 0.3

        now = datetime.now(tz=theme.last_seen_at.tzinfo) if theme.last_seen_at.tzinfo else datetime.utcnow()
        days_ago = (now - theme.last_seen_at).days
        # Decay: 1.0 for today, 0.0 for 90+ days ago
        score = max(0.0, 1.0 - (days_ago / 90.0))
        return float(score)

    def _score_to_priority(self, score: float) -> str:
        """Classify score into priority tier."""
        if score >= 0.75:
            return RecommendationPriority.CRITICAL
        elif score >= 0.50:
            return RecommendationPriority.HIGH
        elif score >= 0.25:
            return RecommendationPriority.MEDIUM
        return RecommendationPriority.LOW
