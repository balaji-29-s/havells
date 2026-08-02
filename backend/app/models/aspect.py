"""
Aspect model — per-aspect sentiment extracted from reviews.
Example: Motor → Negative, Noise → Very Negative, Packaging → Positive
Each aspect belongs to a theme and tracks sentiment distribution.
"""
import uuid
from datetime import datetime

from sqlalchemy import String, Float, Integer, DateTime, ForeignKey, JSON, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Aspect(Base):
    __tablename__ = "aspects"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    theme_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("themes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Aspect identity
    aspect_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    # e.g., "motor", "noise", "packaging", "build_quality", "after_sales_service"

    # Sentiment — per-aspect, NOT overall
    sentiment: Mapped[str] = mapped_column(String(30), nullable=False)
    # very_positive | positive | neutral | negative | very_negative
    sentiment_score: Mapped[float] = mapped_column(Float, nullable=False)  # -1.0 to 1.0
    confidence: Mapped[float] = mapped_column(Float, default=0.0)

    # Distribution across reviews
    positive_count: Mapped[int] = mapped_column(Integer, default=0)
    neutral_count: Mapped[int] = mapped_column(Integer, default=0)
    negative_count: Mapped[int] = mapped_column(Integer, default=0)
    total_mentions: Mapped[int] = mapped_column(Integer, default=0)

    # Sample evidence
    sample_positive: Mapped[list] = mapped_column(JSON, default=list)
    sample_negative: Mapped[list] = mapped_column(JSON, default=list)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    theme: Mapped["Theme"] = relationship("Theme", back_populates="aspects")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Aspect id={self.id} name={self.aspect_name!r} sentiment={self.sentiment!r}>"
