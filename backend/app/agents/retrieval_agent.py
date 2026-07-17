"""
Evidence Retrieval Agent
Responsibility: Hybrid Search — Vector + BM25 + Metadata Filter + Time Filter.
Returns highest-quality supporting reviews for grounding.
"""
from typing import Any, Dict, List, Optional

import numpy as np
import structlog
from rank_bm25 import BM25Okapi
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.config import get_settings
from app.core.vector_store import get_vector_store
from app.models.review import Review, ReviewStatus
from app.schemas.query import QueryFilters

settings = get_settings()
logger = structlog.get_logger(__name__)


def _get_model():
    from app.agents.embedding_agent import get_embedding_model
    return get_embedding_model()


class RetrievalAgent(BaseAgent):
    agent_name = "retrieval_agent"

    def __init__(self, db: AsyncSession):
        super().__init__(db)

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        query = input_data.get("query", "")
        filters: QueryFilters = input_data.get("filters", QueryFilters())
        top_k = input_data.get("top_k", settings.retrieval_top_k)

        log = self.logger.bind(trace_id=trace_id, query=query[:50])
        log.info("retrieval.start", top_k=top_k)

        model = _get_model()
        query_embedding = model.encode(query, normalize_embeddings=True).tolist()

        vector_results = await self._vector_search(query_embedding, filters, top_k * 2)
        bm25_results = await self._bm25_search(
            query=query,
            candidate_ids=[r["review_id"] for r in vector_results],
            filters=filters,
            top_k=top_k * 2,
        )
        fused = self._reciprocal_rank_fusion(vector_results, bm25_results, top_k=top_k)
        review_ids = [r["review_id"] for r in fused]
        reviews = await self._load_reviews(review_ids)

        evidence = []
        for rank_data in fused:
            review = reviews.get(rank_data["review_id"])
            if review:
                evidence.append({
                    "review_id": str(review.id),
                    "text": review.translated_text or review.cleaned_text,
                    "rating": review.rating,
                    "date": review.review_date.isoformat() if review.review_date else None,
                    "product_id": str(review.product_id),
                    "theme": review.primary_theme,
                    "aspects": review.aspects,
                    "sentiment": review.overall_sentiment,
                    "sentiment_score": review.overall_sentiment_score,
                    "source": review.source,
                    "location": review.location,
                    "relevance_score": rank_data["score"],
                    "vector_score": rank_data.get("vector_score"),
                    "bm25_score": rank_data.get("bm25_score"),
                    "retrieval_method": rank_data["method"],
                })

        log.info("retrieval.complete", evidence_count=len(evidence))
        return {
            "evidence": evidence,
            "evidence_count": len(evidence),
            "query_embedding": query_embedding,
            "sufficient": len(evidence) >= settings.min_evidence_count,
        }

    async def _vector_search(self, query_embedding, filters, n_results) -> List[Dict]:
        vector_store = await get_vector_store()
        where_clause = self._build_chroma_where(filters)
        results = vector_store.query_reviews(
            query_embedding=query_embedding,
            n_results=n_results,
            where=where_clause if where_clause else None,
        )
        formatted = []
        if results["ids"] and results["ids"][0]:
            for i, (doc_id, doc, meta, dist) in enumerate(zip(
                results["ids"][0], results["documents"][0],
                results["metadatas"][0], results["distances"][0],
            )):
                similarity = 1.0 - (dist / 2.0)
                formatted.append({
                    "review_id": meta.get("review_id", ""),
                    "score": similarity,
                    "vector_score": similarity,
                    "bm25_score": None,
                    "method": "vector",
                    "rank": i + 1,
                })
        return formatted

    async def _bm25_search(self, query, candidate_ids, filters, top_k) -> List[Dict]:
        if not candidate_ids:
            return []
        stmt = select(Review).where(
            Review.id.in_(candidate_ids),
            Review.status == ReviewStatus.PROCESSED,
        )
        result = await self.db.execute(stmt)
        candidates: List[Review] = result.scalars().all()
        if not candidates:
            return []
        corpus = [(r.translated_text or r.cleaned_text or "").lower().split()
                  for r in candidates]
        query_tokens = query.lower().split()
        bm25 = BM25Okapi(corpus)
        scores = bm25.get_scores(query_tokens)
        ranked = sorted(
            [(candidates[i].id, float(s)) for i, s in enumerate(scores) if s > 0],
            key=lambda x: x[1], reverse=True,
        )[:top_k]
        return [{"review_id": str(rid), "score": score, "vector_score": None,
                 "bm25_score": score, "method": "bm25", "rank": i + 1}
                for i, (rid, score) in enumerate(ranked)]

    def _reciprocal_rank_fusion(self, vector_results, bm25_results, top_k, k=60) -> List[Dict]:
        rrf_scores: Dict[str, Dict] = {}
        for i, r in enumerate(vector_results):
            rid = r["review_id"]
            rrf_scores.setdefault(rid, {"score": 0.0, "vector_score": None, "bm25_score": None, "method": "hybrid"})
            rrf_scores[rid]["score"] += settings.retrieval_vector_weight / (k + i + 1)
            rrf_scores[rid]["vector_score"] = r.get("vector_score")
        for i, r in enumerate(bm25_results):
            rid = r["review_id"]
            rrf_scores.setdefault(rid, {"score": 0.0, "vector_score": None, "bm25_score": None, "method": "hybrid"})
            rrf_scores[rid]["score"] += settings.retrieval_bm25_weight / (k + i + 1)
            rrf_scores[rid]["bm25_score"] = r.get("bm25_score")
        return sorted(
            [{"review_id": rid, **data} for rid, data in rrf_scores.items()],
            key=lambda x: x["score"], reverse=True,
        )[:top_k]

    def _build_chroma_where(self, filters) -> Optional[Dict]:
        conditions = []
        if filters.product_id:
            conditions.append({"product_id": {"$eq": str(filters.product_id)}})
        if filters.min_rating:
            conditions.append({"rating": {"$gte": filters.min_rating}})
        if filters.max_rating:
            conditions.append({"rating": {"$lte": filters.max_rating}})
        if filters.language:
            conditions.append({"language": {"$eq": filters.language}})
        if filters.theme:
            conditions.append({"theme": {"$eq": filters.theme}})
        if filters.sentiment:
            conditions.append({"sentiment": {"$eq": filters.sentiment}})
        if not conditions:
            return None
        if len(conditions) == 1:
            return conditions[0]
        return {"$and": conditions}

    async def _load_reviews(self, review_ids: List[str]) -> Dict[str, Review]:
        if not review_ids:
            return {}
        stmt = select(Review).where(Review.id.in_(review_ids))
        result = await self.db.execute(stmt)
        return {str(r.id): r for r in result.scalars().all()}
