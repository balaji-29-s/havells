"""
Theme Discovery Agent — uses BERTopic (lazy-loaded) or keyword fallback.
"""
from typing import Any, List, Optional
import uuid

import numpy as np
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.config import get_settings
from app.models.review import Review, ReviewStatus
from app.models.theme import Theme

settings = get_settings()
logger = structlog.get_logger(__name__)

# Predefined Havells-specific aspect hierarchy for theme classification
THEME_HIERARCHY = {
    "Noise & Vibration": ["noise", "vibration", "sound", "rattling", "humming"],
    "Motor & Performance": ["motor", "speed", "rpm", "heating", "overheating", "power", "burn"],
    "Build Quality": ["build", "quality", "plastic", "material", "finish", "durability", "rust"],
    "Packaging & Delivery": ["packaging", "package", "box", "delivery", "damaged", "broken"],
    "Installation & Setup": ["installation", "install", "setup", "mounting", "fitting"],
    "Remote & Controls": ["remote", "control", "button", "switch", "response"],
    "Energy Efficiency": ["energy", "electricity", "power", "consumption", "bill", "watt"],
    "After Sales Service": ["service", "warranty", "repair", "technician", "support", "complaint"],
    "Value for Money": ["price", "value", "worth", "expensive", "cheap", "cost"],
    "Aesthetic & Design": ["design", "look", "color", "appearance", "style", "size"],
}


class ThemeAgent(BaseAgent):
    """
    Discovers and persists recurring themes from processed reviews using BERTopic.
    Assigns each review to its primary theme.
    """

    agent_name = "theme_agent"

    def __init__(self, db: AsyncSession):
        super().__init__(db)
        self._topic_model: Optional[BERTopic] = None

    def _build_topic_model(self):
        """Construct BERTopic model — lazy import so Docker build stays fast."""
        try:
            from bertopic import BERTopic
            from bertopic.representation import KeyBERTInspired
            from hdbscan import HDBSCAN
            from umap import UMAP
            from sklearn.feature_extraction.text import CountVectorizer

            umap_model = UMAP(n_neighbors=15, n_components=5, min_dist=0.0,
                              metric="cosine", random_state=42)
            hdbscan_model = HDBSCAN(min_cluster_size=settings.topic_min_cluster_size,
                                    min_samples=3, metric="euclidean",
                                    cluster_selection_method="eom", prediction_data=True)
            vectorizer_model = CountVectorizer(ngram_range=settings.topic_n_gram_range,
                                               stop_words="english", min_df=2)
            return BERTopic(umap_model=umap_model, hdbscan_model=hdbscan_model,
                            vectorizer_model=vectorizer_model,
                            representation_model=KeyBERTInspired(),
                            calculate_probabilities=True, verbose=False)
        except ImportError:
            logger.warning("theme_agent.bertopic_unavailable_using_keyword_fallback")
            return None

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Run topic modeling on all pending reviews for a product.
        input_data: {"product_id": str, "min_reviews": int}
        """
        product_id = input_data.get("product_id")
        log = self.logger.bind(trace_id=trace_id, product_id=product_id)

        # Fetch processed reviews for this product
        stmt = select(Review).where(
            Review.product_id == product_id,
            Review.status == ReviewStatus.PENDING,
            Review.is_spam == False,
            Review.cleaned_text.isnot(None),
        )
        result = await self.db.execute(stmt)
        reviews: List[Review] = result.scalars().all()

        if len(reviews) < settings.topic_min_cluster_size:
            log.info("theme_agent.insufficient_reviews", count=len(reviews))
            return {
                "themes_found": 0,
                "message": "Insufficient reviews for topic modeling",
                "confidence": 0.0,
            }

        # Get texts — prefer translated text for Hindi/regional reviews
        texts = [
            (r.translated_text or r.cleaned_text) for r in reviews
        ]

        log.info("theme_agent.modeling_start", review_count=len(texts))

        # Run BERTopic (falls back to keyword matching if unavailable)
        topic_model = self._build_topic_model()

        if topic_model is None:
            # Keyword-based fallback — match reviews to Havells hierarchy directly
            return await self._keyword_fallback(reviews, product_id, log)

        topics, probs = topic_model.fit_transform(texts)

        # Build theme objects
        topic_info = topic_model.get_topic_info()
        saved_themes = []

        for _, row in topic_info.iterrows():
            topic_id = row["Topic"]
            if topic_id == -1:
                continue  # Skip outlier cluster

            # Get keywords for this topic
            topic_words = topic_model.get_topic(topic_id)
            keywords = [word for word, _ in topic_words[:10]] if topic_words else []

            # Get representative documents
            rep_docs = topic_model.get_representative_docs(topic_id)

            # Map to Havells hierarchy
            theme_name, parent_theme = self._map_to_hierarchy(keywords)
            if not theme_name:
                theme_name = " | ".join(keywords[:3]).title()

            # Calculate confidence from probability distribution
            topic_probs = [probs[i][topic_id] for i, t in enumerate(topics) if t == topic_id and i < len(probs)]
            avg_confidence = float(np.mean(topic_probs)) if topic_probs else 0.5

            # Find review count for this topic
            review_count = sum(1 for t in topics if t == topic_id)

            # Calculate avg sentiment for this theme
            theme_reviews = [reviews[i] for i, t in enumerate(topics) if t == topic_id]
            avg_sentiment = self._calculate_avg_sentiment(theme_reviews)

            # Upsert theme
            existing = await self._find_existing_theme(product_id, theme_name)
            if existing:
                existing.review_count = max(existing.review_count, review_count)
                existing.confidence = avg_confidence
                existing.keywords = keywords
                existing.avg_sentiment_score = avg_sentiment
                saved_themes.append(existing)
            else:
                theme = Theme(
                    product_id=product_id,
                    name=theme_name,
                    parent_theme=parent_theme,
                    keywords=keywords,
                    representative_docs=list(rep_docs[:3]),
                    review_count=review_count,
                    confidence=avg_confidence,
                    avg_sentiment_score=avg_sentiment,
                    first_seen_at=min((r.review_date for r in theme_reviews if r.review_date), default=None),
                    last_seen_at=max((r.review_date for r in theme_reviews if r.review_date), default=None),
                )
                self.db.add(theme)
                await self.db.flush()
                saved_themes.append(theme)

            # Assign primary theme back to reviews
            for i, (review, topic) in enumerate(zip(reviews, topics)):
                if topic == topic_id:
                    review.primary_theme = theme_name
                    theme_list = review.themes or []
                    if theme_name not in theme_list:
                        theme_list.append(theme_name)
                    review.themes = theme_list

        log.info("theme_agent.complete", themes_found=len(saved_themes))
        return {
            "themes_found": len(saved_themes),
            "confidence": float(np.mean([t.confidence for t in saved_themes])) if saved_themes else 0.0,
            "themes": [t.name for t in saved_themes],
        }

    async def _keyword_fallback(self, reviews: List[Review], product_id: str, log) -> dict:
        """Simple keyword-based theme assignment when BERTopic is unavailable."""
        from collections import defaultdict
        theme_buckets = defaultdict(list)
        for review in reviews:
            text = (review.translated_text or review.cleaned_text or "").lower()
            matched = False
            for theme_name, keywords in THEME_HIERARCHY.items():
                if any(kw in text for kw in keywords):
                    theme_buckets[theme_name].append(review)
                    review.primary_theme = theme_name
                    review.themes = [theme_name]
                    matched = True
                    break
            if not matched:
                theme_buckets["General Feedback"].append(review)
        saved = 0
        for theme_name, theme_reviews in theme_buckets.items():
            if not theme_reviews:
                continue
            existing = await self._find_existing_theme(product_id, theme_name)
            kws = list(THEME_HIERARCHY.get(theme_name, []))[:5]
            if not existing:
                theme = Theme(product_id=product_id, name=theme_name,
                              keywords=kws, review_count=len(theme_reviews), confidence=0.7)
                self.db.add(theme)
                saved += 1
        await self.db.flush()
        return {"themes_found": saved, "confidence": 0.7,
                "themes": list(theme_buckets.keys()), "method": "keyword_fallback"}

    def _map_to_hierarchy(self, keywords: List[str]) -> tuple[str, Optional[str]]:
        """Map discovered keywords to Havells theme hierarchy."""
        best_match = None
        best_score = 0

        keywords_lower = [k.lower() for k in keywords]

        for theme_name, theme_keywords in THEME_HIERARCHY.items():
            score = sum(1 for kw in theme_keywords if any(kw in word for word in keywords_lower))
            if score > best_score:
                best_score = score
                best_match = theme_name

        if best_match and best_score > 0:
            return best_match, None
        return None, None

    def _calculate_avg_sentiment(self, reviews: List[Review]) -> Optional[float]:
        """Calculate average sentiment score across reviews."""
        scores = [r.overall_sentiment_score for r in reviews if r.overall_sentiment_score is not None]
        if not scores:
            return None
        return float(sum(scores) / len(scores))

    async def _find_existing_theme(self, product_id: str, theme_name: str) -> Optional[Theme]:
        """Find existing theme by product and name."""
        stmt = select(Theme).where(
            Theme.product_id == product_id,
            Theme.name == theme_name,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
