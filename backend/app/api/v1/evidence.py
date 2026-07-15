"""
Evidence API — browse and filter supporting reviews.

Endpoints:
  POST /evidence/search     — Hybrid search for evidence
  GET  /evidence/{review_id} — Get a specific review with full detail
"""
import uuid
from typing import List, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.agents.retrieval_agent import RetrievalAgent
from app.schemas.query import EvidenceItem, QueryFilters

router = APIRouter()
logger = structlog.get_logger(__name__)


class EvidenceSearchRequest:
    """Evidence search request — not using Pydantic here for simplicity in routing."""
    pass


from pydantic import BaseModel

class EvidenceSearchBody(BaseModel):
    query: str
    filters: QueryFilters = QueryFilters()
    top_k: int = 20


@router.post(
    "/evidence/search",
    response_model=List[EvidenceItem],
    summary="Search for evidence using hybrid retrieval",
)
async def search_evidence(
    body: EvidenceSearchBody,
    db: AsyncSession = Depends(get_db),
) -> List[EvidenceItem]:
    """
    Perform hybrid (vector + BM25 + metadata) search over customer reviews.
    Returns ranked evidence with relevance scores.
    """
    agent = RetrievalAgent(db)
    result = await agent.run(
        input_data={
            "query": body.query,
            "filters": body.filters,
            "top_k": body.top_k,
        }
    )
    evidence = result.get("evidence", [])
    return [EvidenceItem(**e) for e in evidence]


@router.get(
    "/evidence/{review_id}",
    summary="Get full detail for a specific review",
)
async def get_evidence(
    review_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    from app.models.review import Review
    stmt = select(Review).where(Review.id == review_id)
    result = await db.execute(stmt)
    review = result.scalar_one_or_none()

    if not review:
        raise HTTPException(status_code=404, detail="Review not found.")

    return {
        "id": str(review.id),
        "text": review.translated_text or review.cleaned_text,
        "raw_text": review.raw_text,
        "rating": review.rating,
        "original_language": review.original_language,
        "is_translated": review.is_translated,
        "themes": review.themes,
        "primary_theme": review.primary_theme,
        "aspects": review.aspects,
        "sentiment": review.overall_sentiment,
        "sentiment_score": review.overall_sentiment_score,
        "review_date": review.review_date.isoformat() if review.review_date else None,
        "source": review.source,
        "location": review.location,
        "status": review.status,
    }
