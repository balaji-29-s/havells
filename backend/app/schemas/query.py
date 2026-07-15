"""Pydantic schemas for query input/output."""
from datetime import datetime
from typing import Any, Dict, List, Optional
import uuid
import enum

from pydantic import BaseModel, Field


class QueryType(str, enum.Enum):
    TREND_QUERY = "trend_query"
    COMPARISON_QUERY = "comparison_query"
    PRODUCT_QUERY = "product_query"
    THEME_QUERY = "theme_query"
    RECOMMENDATION_QUERY = "recommendation_query"
    SUMMARY_QUERY = "summary_query"
    EVIDENCE_QUERY = "evidence_query"


class QueryFilters(BaseModel):
    """Optional filters to narrow retrieval scope."""
    product_id: Optional[uuid.UUID] = None
    category: Optional[str] = None
    theme: Optional[str] = None
    aspect: Optional[str] = None
    sentiment: Optional[str] = None
    min_rating: Optional[float] = Field(None, ge=1.0, le=5.0)
    max_rating: Optional[float] = Field(None, ge=1.0, le=5.0)
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    language: Optional[str] = None
    source: Optional[str] = None


class QueryRequest(BaseModel):
    """Incoming query request from dashboard or API."""
    query: str = Field(..., min_length=5, max_length=1000)
    filters: QueryFilters = Field(default_factory=QueryFilters)
    session_id: Optional[str] = None
    top_k: int = Field(default=20, ge=1, le=100)


class EvidenceItem(BaseModel):
    """A single piece of supporting evidence."""
    review_id: str
    text: Optional[str]
    rating: Optional[float]
    date: Optional[str]
    product_id: str
    theme: Optional[str]
    aspects: Optional[Dict[str, str]]
    sentiment: Optional[str]
    sentiment_score: Optional[float]
    source: Optional[str]
    location: Optional[str]
    relevance_score: float
    retrieval_method: str


class QueryResponse(BaseModel):
    """Response to a product intelligence query."""
    answer: str
    confidence: float
    confidence_label: str
    confidence_components: Dict[str, float] = {}
    evidence: List[EvidenceItem]
    evidence_count: int
    query_type: str
    refused: bool
    refusal_reason: Optional[str] = None
    is_grounded: bool
    grounding_score: float = 0.0
    llm_tokens_used: Optional[int] = None
    trace_id: Optional[str] = None
