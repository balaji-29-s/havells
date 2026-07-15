"""Pydantic schemas for review input/output."""
from datetime import datetime
from typing import Dict, List, Optional
import uuid

from pydantic import BaseModel, Field, field_validator


class RawReviewInput(BaseModel):
    """Input schema for a single review upload."""
    product_id: uuid.UUID
    text: str = Field(..., min_length=5, max_length=10000)
    rating: Optional[float] = Field(None, ge=1.0, le=5.0)
    source: Optional[str] = Field(None, max_length=100)
    location: Optional[str] = Field(None, max_length=200)
    reviewer_id: Optional[str] = Field(None, max_length=200)
    review_date: Optional[datetime] = None

    @field_validator("rating")
    @classmethod
    def validate_rating(cls, v: Optional[float]) -> Optional[float]:
        if v is not None:
            return round(v, 1)
        return v


class BulkReviewUpload(BaseModel):
    """Batch upload schema."""
    product_id: uuid.UUID
    reviews: List[RawReviewInput] = Field(..., min_length=1, max_length=10000)


class ReviewResponse(BaseModel):
    """Response schema for a processed review."""
    id: uuid.UUID
    product_id: uuid.UUID
    cleaned_text: Optional[str]
    rating: Optional[float]
    original_language: Optional[str]
    is_translated: bool
    status: str
    is_spam: bool
    themes: List[str]
    primary_theme: Optional[str]
    aspects: Dict[str, str]
    overall_sentiment: Optional[str]
    overall_sentiment_score: Optional[float]
    review_date: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class UploadResponse(BaseModel):
    """Response after upload."""
    success: bool
    message: str
    trace_id: str
    processed: int
    spam: int
    duplicates: int
    translated: int
    review_ids: List[str]
