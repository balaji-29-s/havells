"""
Review model — stores cleaned, enriched customer reviews.
Includes original text, cleaned text, language, translation, and all extracted metadata.
"""
import uuid
from datetime import datetime

from sqlalchemy import (
    String, Text, Float, Integer, Boolean, DateTime,
    ForeignKey, JSON, Enum, func
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum

from app.core.database import Base


class ReviewStatus(str, enum.Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    PROCESSED = "processed"
    SPAM = "spam"
    REJECTED = "rejected"


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # Raw input
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    raw_rating: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Cleaned / processed text
    cleaned_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    translated_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Language metadata
    original_language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    is_translated: Mapped[bool] = mapped_column(Boolean, default=False)

    # Normalized rating (1.0–5.0)
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Source metadata
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)  # amazon, flipkart, internal
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reviewer_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    review_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    # Processing flags
    status: Mapped[ReviewStatus] = mapped_column(
        Enum(ReviewStatus), default=ReviewStatus.PENDING, index=True
    )
    is_spam: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    spam_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    duplicate_of: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reviews.id"), nullable=True
    )

    # Extracted intelligence
    themes: Mapped[list] = mapped_column(JSON, default=list)           # ["Noise Issue", "Motor Problem"]
    primary_theme: Mapped[str | None] = mapped_column(String(200), nullable=True)
    aspects: Mapped[dict] = mapped_column(JSON, default=dict)          # {"motor": "negative", "noise": "very_negative"}
    overall_sentiment: Mapped[str | None] = mapped_column(String(50), nullable=True)
    overall_sentiment_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Embedding reference (stored in ChromaDB; this is the ID)
    embedding_id: Mapped[str | None] = mapped_column(String(200), nullable=True, unique=True)

    # Processing timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    product: Mapped["Product"] = relationship("Product", back_populates="reviews")  # noqa: F821
    citations: Mapped[list["Citation"]] = relationship(  # noqa: F821
        "Citation", back_populates="review", lazy="select"
    )

    def __repr__(self) -> str:
        return f"<Review id={self.id} product_id={self.product_id} status={self.status}>"
