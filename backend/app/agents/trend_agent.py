"""
Trend Agent
Responsibility: Maintain issue trends — moving averages, spike detection, trend direction.

Computes daily TrendMetric records and detects anomalies.
"""
from datetime import datetime, timedelta, date
from typing import Any, Dict, List, Optional
from collections import defaultdict

import numpy as np
import structlog
from sqlalchemy import select, func as sql_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.config import get_settings
from app.models.review import Review, ReviewStatus
from app.models.theme import Theme
from app.models.trend_metric import TrendMetric

settings = get_settings()
logger = structlog.get_logger(__name__)


class TrendAgent(BaseAgent):
    """
    Computes and updates trend metrics for all products and their themes.
    Detects spikes, calculates moving averages, and determines trend direction.
    """

    agent_name = "trend_agent"

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Compute trends for a product.
        input_data: {"product_id": str, "days_back": int}
        """
        product_id = input_data.get("product_id")
        days_back = input_data.get("days_back", settings.trend_window_days * 2)

        log = self.logger.bind(trace_id=trace_id, product_id=product_id)
        log.info("trend_agent.start", product_id=product_id, days_back=days_back)

        # Date range
        end_date = datetime.utcnow().date()
        start_date = end_date - timedelta(days=days_back)

        # Fetch all processed reviews in range
        from datetime import timezone
        start_dt = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc)
        stmt = select(Review).where(
            Review.product_id == product_id,
            Review.status == ReviewStatus.PROCESSED,
            Review.is_spam == False,
            Review.review_date >= start_dt,
        )
        result = await self.db.execute(stmt)
        reviews: List[Review] = result.scalars().all()

        if not reviews:
            log.info("trend_agent.no_reviews")
            return {"metrics_computed": 0}

        # Fetch themes for this product
        theme_stmt = select(Theme).where(Theme.product_id == product_id)
        theme_result = await self.db.execute(theme_stmt)
        themes: List[Theme] = theme_result.scalars().all()

        # ── Daily aggregation ──────────────────────────────────────
        daily_data = self._aggregate_by_day(reviews)

        # ── Compute moving averages and spikes ────────────────────
        sorted_dates = sorted(daily_data.keys())
        volume_series = [daily_data[d]["count"] for d in sorted_dates]
        sentiment_series = [daily_data[d]["avg_sentiment"] for d in sorted_dates]
        rating_series = [daily_data[d]["avg_rating"] for d in sorted_dates]

        ma7 = self._moving_average(volume_series, window=7)
        ma30 = self._moving_average(volume_series, window=30)
        spikes = self._detect_spikes(volume_series, ma7)
        trend_dir, velocity = self._calculate_trend_direction(volume_series)

        # ── Persist TrendMetric records ───────────────────────────
        metrics_saved = 0
        for i, d in enumerate(sorted_dates):
            # Check for existing metric
            existing = await self._find_metric(product_id, d)
            data = daily_data[d]

            if existing:
                metric = existing
            else:
                metric = TrendMetric(
                    product_id=product_id,
                    metric_date=d,
                    period="daily",
                )
                self.db.add(metric)

            metric.review_count = data["count"]
            metric.complaint_count = data["complaint_count"]
            metric.positive_count = data["positive_count"]
            metric.avg_sentiment_score = data["avg_sentiment"]
            metric.avg_rating = data["avg_rating"]
            metric.moving_avg_7d = ma7[i] if i < len(ma7) else None
            metric.moving_avg_30d = ma30[i] if i < len(ma30) else None
            metric.is_spike = spikes[i] if i < len(spikes) else False
            metric.spike_magnitude = data["count"] / ma7[i] if (i < len(ma7) and ma7[i] is not None and ma7[i] > 0) else None
            metric.trend_direction = trend_dir
            metric.trend_velocity = velocity
            metrics_saved += 1

        # ── Update theme trend fields ─────────────────────────────
        for theme in themes:
            theme_reviews = [r for r in reviews if theme.name in (r.themes or [])]
            if not theme_reviews:
                continue

            theme_daily = self._aggregate_by_day(theme_reviews)
            theme_volumes = [theme_daily[d]["count"] for d in sorted(theme_daily.keys())]
            t_dir, t_vel = self._calculate_trend_direction(theme_volumes)
            theme.trend_direction = t_dir
            theme.trend_velocity = t_vel
            theme.is_emerging = t_vel > 0.5 if t_vel else False

        await self.db.flush()

        log.info("trend_agent.complete", metrics_saved=metrics_saved)
        return {
            "metrics_computed": metrics_saved,
            "trend_direction": trend_dir,
            "trend_velocity": velocity,
        }

    def _aggregate_by_day(self, reviews: List[Review]) -> Dict[date, Dict]:
        """Aggregate reviews into daily buckets."""
        daily: Dict[date, Dict] = defaultdict(lambda: {
            "count": 0, "complaint_count": 0, "positive_count": 0,
            "sentiments": [], "ratings": [],
        })

        for review in reviews:
            if not review.review_date:
                continue
            d = review.review_date.date() if hasattr(review.review_date, "date") else review.review_date
            daily[d]["count"] += 1

            score = review.overall_sentiment_score
            if score is not None:
                daily[d]["sentiments"].append(score)
                if score < -0.2:
                    daily[d]["complaint_count"] += 1
                elif score > 0.2:
                    daily[d]["positive_count"] += 1

            if review.rating:
                daily[d]["ratings"].append(review.rating)

        # Compute averages
        for d, data in daily.items():
            data["avg_sentiment"] = float(np.mean(data["sentiments"])) if data["sentiments"] else 0.0
            data["avg_rating"] = float(np.mean(data["ratings"])) if data["ratings"] else None

        return daily

    def _moving_average(self, series: List[float], window: int) -> List[Optional[float]]:
        """Compute simple moving average."""
        result = []
        for i in range(len(series)):
            if i < window - 1:
                result.append(None)
            else:
                result.append(float(np.mean(series[i - window + 1:i + 1])))
        return result

    def _detect_spikes(self, series: List[float], ma: List[Optional[float]]) -> List[bool]:
        """
        Detect statistical spikes.
        A spike is when value > MA + (std_multiplier × std_dev).
        """
        valid_ma = [v for v in ma if v is not None]
        if not valid_ma:
            return [False] * len(series)

        std_dev = float(np.std(valid_ma)) if len(valid_ma) > 1 else 0.0
        threshold = settings.spike_std_multiplier * std_dev

        spikes = []
        for i, value in enumerate(series):
            if value is None or ma[i] is None:
                spikes.append(False)
                continue
            spikes.append(value > ma[i] + threshold)

        return spikes

    def _calculate_trend_direction(self, series: List[float]) -> tuple[str, float]:
        """
        Compute trend direction and velocity using linear regression slope.
        Returns: (direction, velocity)
          direction: "rising" | "stable" | "declining"
          velocity: normalized slope (-1.0 to 1.0)
        """
        if len(series) < 3:
            return "stable", 0.0

        x = np.arange(len(series), dtype=float)
        y = np.array(series, dtype=float)

        # Fit linear regression
        slope, _ = np.polyfit(x, y, 1)

        # Normalize velocity by mean volume
        mean_vol = np.mean(y) if np.mean(y) > 0 else 1.0
        velocity = float(slope / mean_vol)

        if velocity > 0.05:
            direction = "rising"
        elif velocity < -0.05:
            direction = "declining"
        else:
            direction = "stable"

        return direction, round(velocity, 4)

    async def _find_metric(self, product_id: str, metric_date: date) -> Optional[TrendMetric]:
        """Find existing metric for product+date."""
        stmt = select(TrendMetric).where(
            TrendMetric.product_id == product_id,
            TrendMetric.metric_date == metric_date,
            TrendMetric.period == "daily",
        )
        result = await self.db.execute(stmt)
        return result.scalars().first()
