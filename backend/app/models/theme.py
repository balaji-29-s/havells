"""
Theme model — recurring issue clusters discovered by BERTopic.
Each theme belongs to a product and tracks volume, trend, and confidence.
"""
import uuid
from datetime import datetime

from sqlalchemy import String, Text, Float, Integer, Boolean, DateTime, ForeignKey, JSON, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Theme(Base):
    __tablename__ = "themes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Theme identity
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    parent_theme: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    keywords: Mapped[list] = mapped_column(JSON, default=list)         # Top keywords from BERTopic
    representative_docs: Mapped[list] = mapped_column(JSON, default=list)  # Sample reviews

    # Metrics
    review_count: Mapped[int] = mapped_column(Integer, default=0)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)      # 0.0 – 1.0
    avg_sentiment_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Trend
    trend_direction: Mapped[str | None] = mapped_column(String(20), nullable=True)  # rising|stable|declining
    trend_velocity: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Business impact
    priority: Mapped[str | None] = mapped_column(String(20), nullable=True)  # critical|high|medium|low
    priority_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_emerging: Mapped[bool] = mapped_column(Boolean, default=False)
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)

    # Embedding reference
    embedding_id: Mapped[str | None] = mapped_column(String(200), nullable=True, unique=True)

    first_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    product: Mapped["Product"] = relationship("Product", back_populates="themes")  # noqa: F821
    aspects: Mapped[list["Aspect"]] = relationship(  # noqa: F821
        "Aspect", back_populates="theme", lazy="select"
    )

    def __repr__(self) -> str:
        return f"<Theme id={self.id} name={self.name!r} priority={self.priority}>"
