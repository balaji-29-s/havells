"""
TrendMetric model — time-series data for issue tracking.
Stores daily aggregates per product/theme for trend analysis.
"""
import uuid
from datetime import datetime, date

from sqlalchemy import String, Float, Integer, Boolean, DateTime, Date, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class TrendMetric(Base):
    __tablename__ = "trend_metrics"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    theme_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("themes.id", ondelete="SET NULL"), nullable=True, index=True
    )

    # Time period
    metric_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    period: Mapped[str] = mapped_column(String(20), default="daily")  # daily|weekly|monthly

    # Volume metrics
    review_count: Mapped[int] = mapped_column(Integer, default=0)
    complaint_count: Mapped[int] = mapped_column(Integer, default=0)
    positive_count: Mapped[int] = mapped_column(Integer, default=0)

    # Sentiment metrics
    avg_sentiment_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_rating: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Trend indicators
    moving_avg_7d: Mapped[float | None] = mapped_column(Float, nullable=True)
    moving_avg_30d: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_spike: Mapped[bool] = mapped_column(Boolean, default=False)
    spike_magnitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    trend_direction: Mapped[str | None] = mapped_column(String(20), nullable=True)
    trend_velocity: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Business impact
    priority_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    product: Mapped["Product"] = relationship("Product", back_populates="trend_metrics")  # noqa: F821

    def __repr__(self) -> str:
        return f"<TrendMetric product_id={self.product_id} date={self.metric_date}>"
