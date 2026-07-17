"""
Embedding Agent
Responsibility: Generate embeddings for reviews and themes, store in ChromaDB.
Model loads lazily on first use — no build-time download required.
"""
from typing import Any, List, Optional

import numpy as np
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.config import get_settings
from app.core.vector_store import get_vector_store
from app.models.review import Review, ReviewStatus
from app.models.theme import Theme

settings = get_settings()
logger = structlog.get_logger(__name__)

_model_instance = None


def get_embedding_model():
    """Lazy-load sentence transformer model on first call. Uses GPU if available."""
    global _model_instance
    if _model_instance is None:
        try:
            import torch
            from sentence_transformers import SentenceTransformer
            device = "cuda" if torch.cuda.is_available() else "cpu"
            logger.info("embedding.loading_model", model=settings.embedding_model, device=device)
            _model_instance = SentenceTransformer(settings.embedding_model, device=device)
            logger.info("embedding.model_ready", device=device)
        except Exception as e:
            logger.error("embedding.model_load_failed", error=str(e))
            raise
    return _model_instance


class EmbeddingAgent(BaseAgent):
    agent_name = "embedding_agent"
    DEDUP_THRESHOLD = 0.97

    def __init__(self, db: AsyncSession):
        super().__init__(db)

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        product_id = input_data.get("product_id")
        include_themes = input_data.get("include_themes", True)
        log = self.logger.bind(trace_id=trace_id, product_id=product_id)

        model = get_embedding_model()
        vector_store = await get_vector_store()

        review_count = await self._embed_reviews(product_id, vector_store, model, log)
        theme_count = 0
        if include_themes:
            theme_count = await self._embed_themes(product_id, vector_store, model, log)

        return {"reviews_embedded": review_count, "themes_embedded": theme_count}

    async def _embed_reviews(self, product_id, vector_store, model, log) -> int:
        stmt = select(Review).where(
            Review.product_id == product_id,
            Review.status == ReviewStatus.PENDING,
            Review.is_spam == False,
            Review.cleaned_text.isnot(None),
            Review.embedding_id.is_(None),
        )
        result = await self.db.execute(stmt)
        reviews: List[Review] = result.scalars().all()

        if not reviews:
            return 0

        texts = [self._get_embed_text(r) for r in reviews]
        embeddings = model.encode(texts, batch_size=settings.embedding_batch_size,
                                  show_progress_bar=False, normalize_embeddings=True)

        ids, embed_list, documents, metadatas = [], [], [], []
        for review, embedding, text in zip(reviews, embeddings, texts):
            eid = f"rev_{review.id}"
            ids.append(eid)
            embed_list.append(embedding.tolist())
            documents.append(text)
            metadatas.append({
                "review_id": str(review.id),
                "product_id": str(review.product_id),
                "rating": float(review.rating) if review.rating else 0.0,
                "language": review.original_language or "en",
                "source": review.source or "unknown",
                "date": review.review_date.isoformat() if review.review_date else "",
                "theme": review.primary_theme or "",
                "sentiment": review.overall_sentiment or "neutral",
                "sentiment_score": float(review.overall_sentiment_score) if review.overall_sentiment_score else 0.0,
            })
            review.embedding_id = eid
            review.status = ReviewStatus.PROCESSED

        vector_store.upsert_reviews(ids, embed_list, documents, metadatas)
        await self.db.flush()
        log.info("embedding_agent.reviews_stored", count=len(ids))
        return len(ids)

    async def _embed_themes(self, product_id, vector_store, model, log) -> int:
        stmt = select(Theme).where(
            Theme.product_id == product_id,
            Theme.embedding_id.is_(None),
        )
        result = await self.db.execute(stmt)
        themes: List[Theme] = result.scalars().all()

        if not themes:
            return 0

        texts = [f"{t.name}. {' '.join(t.keywords[:5])}" for t in themes]
        embeddings = model.encode(texts, batch_size=32, show_progress_bar=False, normalize_embeddings=True)

        ids, embed_list, documents, metadatas = [], [], [], []
        for theme, embedding, text in zip(themes, embeddings, texts):
            eid = f"theme_{theme.id}"
            ids.append(eid)
            embed_list.append(embedding.tolist())
            documents.append(text)
            metadatas.append({
                "theme_id": str(theme.id),
                "product_id": str(theme.product_id),
                "theme_name": theme.name,
                "review_count": theme.review_count,
                "confidence": float(theme.confidence),
            })
            theme.embedding_id = eid

        vector_store.upsert_themes(ids, embed_list, documents, metadatas)
        await self.db.flush()
        return len(ids)

    def _get_embed_text(self, review: Review) -> str:
        text = review.translated_text or review.cleaned_text or review.raw_text
        rating_prefix = f"Rating: {review.rating}/5. " if review.rating else ""
        return f"{rating_prefix}{text}"

    def encode_single(self, text: str) -> List[float]:
        model = get_embedding_model()
        return model.encode(text, normalize_embeddings=True).tolist()
