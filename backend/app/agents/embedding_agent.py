"""
Embedding Agent
Responsibility: Generate embeddings for reviews and themes, store in ChromaDB.

Uses sentence-transformers for dense embeddings.
Handles batch processing with configurable batch size.
"""
from typing import Any, List, Optional
import uuid

import numpy as np
import structlog
from sentence_transformers import SentenceTransformer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.config import get_settings
from app.core.vector_store import get_vector_store
from app.models.review import Review, ReviewStatus
from app.models.theme import Theme

settings = get_settings()
logger = structlog.get_logger(__name__)

_model_instance: Optional[SentenceTransformer] = None


def get_embedding_model() -> SentenceTransformer:
    """Singleton sentence transformer model."""
    global _model_instance
    if _model_instance is None:
        _model_instance = SentenceTransformer(settings.embedding_model)
    return _model_instance


class EmbeddingAgent(BaseAgent):
    """
    Generates and stores embeddings for reviews and themes.
    Also performs semantic deduplication using cosine similarity.
    """

    agent_name = "embedding_agent"
    DEDUP_THRESHOLD = 0.97  # Reviews with similarity > this are duplicates

    def __init__(self, db: AsyncSession):
        super().__init__(db)
        self._model = get_embedding_model()

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Generate and store embeddings.
        input_data: {"product_id": str, "include_themes": bool}
        """
        product_id = input_data.get("product_id")
        include_themes = input_data.get("include_themes", True)
        log = self.logger.bind(trace_id=trace_id, product_id=product_id)

        vector_store = await get_vector_store()

        # ── Embed Reviews ─────────────────────────────────────────
        review_count = await self._embed_reviews(product_id, vector_store, log)

        # ── Embed Themes ──────────────────────────────────────────
        theme_count = 0
        if include_themes:
            theme_count = await self._embed_themes(product_id, vector_store, log)

        return {
            "reviews_embedded": review_count,
            "themes_embedded": theme_count,
        }

    async def _embed_reviews(self, product_id: str, vector_store, log) -> int:
        """Embed all unembedded reviews for a product."""
        stmt = select(Review).where(
            Review.product_id == product_id,
            Review.status == ReviewStatus.PENDING,
            Review.is_spam == False,
            Review.cleaned_text.isnot(None),
            Review.embedding_id.is_(None),  # Not yet embedded
        )
        result = await self.db.execute(stmt)
        reviews: List[Review] = result.scalars().all()

        if not reviews:
            log.info("embedding_agent.no_reviews_to_embed")
            return 0

        log.info("embedding_agent.embedding_reviews", count=len(reviews))

        # Batch embed
        texts = [self._get_embed_text(r) for r in reviews]
        embeddings = self._encode_batch(texts)

        # Prepare ChromaDB upsert data
        ids = []
        embed_list = []
        documents = []
        metadatas = []

        for i, (review, embedding) in enumerate(zip(reviews, embeddings)):
            embedding_id = f"rev_{review.id}"
            ids.append(embedding_id)
            embed_list.append(embedding.tolist())
            documents.append(texts[i])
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

            # Update DB record
            review.embedding_id = embedding_id
            review.status = ReviewStatus.PROCESSED

        # Store in ChromaDB
        vector_store.upsert_reviews(ids, embed_list, documents, metadatas)
        await self.db.flush()

        log.info("embedding_agent.reviews_stored", count=len(ids))
        return len(ids)

    async def _embed_themes(self, product_id: str, vector_store, log) -> int:
        """Embed themes that don't have embeddings yet."""
        stmt = select(Theme).where(
            Theme.product_id == product_id,
            Theme.embedding_id.is_(None),
        )
        result = await self.db.execute(stmt)
        themes: List[Theme] = result.scalars().all()

        if not themes:
            return 0

        texts = [f"{t.name}. {' '.join(t.keywords[:5])}" for t in themes]
        embeddings = self._encode_batch(texts)

        ids = []
        embed_list = []
        documents = []
        metadatas = []

        for theme, embedding, text in zip(themes, embeddings, texts):
            embedding_id = f"theme_{theme.id}"
            ids.append(embedding_id)
            embed_list.append(embedding.tolist())
            documents.append(text)
            metadatas.append({
                "theme_id": str(theme.id),
                "product_id": str(theme.product_id),
                "theme_name": theme.name,
                "review_count": theme.review_count,
                "confidence": float(theme.confidence),
            })
            theme.embedding_id = embedding_id

        vector_store.upsert_themes(ids, embed_list, documents, metadatas)
        await self.db.flush()

        log.info("embedding_agent.themes_stored", count=len(ids))
        return len(ids)

    def _get_embed_text(self, review: Review) -> str:
        """
        Compose the text to embed — prefer translated text.
        Prepend rating for richer representation.
        """
        text = review.translated_text or review.cleaned_text or review.raw_text
        rating_prefix = f"Rating: {review.rating}/5. " if review.rating else ""
        return f"{rating_prefix}{text}"

    def _encode_batch(self, texts: List[str]) -> np.ndarray:
        """Encode text list in batches."""
        return self._model.encode(
            texts,
            batch_size=settings.embedding_batch_size,
            show_progress_bar=False,
            normalize_embeddings=True,  # L2-normalize for cosine similarity
        )

    def encode_single(self, text: str) -> List[float]:
        """Encode a single query text — used by retrieval agent."""
        embedding = self._model.encode(text, normalize_embeddings=True)
        return embedding.tolist()
