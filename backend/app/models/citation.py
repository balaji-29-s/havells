"""
Citation model — links generated answers/recommendations to supporting reviews.
Every AI-generated statement must have citations. Zero citations = refused answer.
"""
import uuid
from datetime import datetime

from sqlalchemy import String, Text, Float, Integer, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Citation(Base):
    __tablename__ = "citations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    review_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False, index=True
    )

    # What this citation supports
    query_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    recommendation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("recommendations.id", ondelete="SET NULL"), nullable=True
    )

    # Citation metadata
    relevance_score: Mapped[float] = mapped_column(Float, nullable=False)   # 0.0 – 1.0
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)        # Relevant excerpt
    rank: Mapped[int] = mapped_column(Integer, default=0)                   # Position in evidence list

    # How this review was retrieved
    retrieval_method: Mapped[str | None] = mapped_column(String(50), nullable=True)  # vector|bm25|hybrid
    vector_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    bm25_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    review: Mapped["Review"] = relationship("Review", back_populates="citations")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Citation review_id={self.review_id} relevance={self.relevance_score:.2f}>"
