"""
Aspect Sentiment Agent
Responsibility: Detect sentiment PER ASPECT — not overall sentiment.

Example output:
  Motor → Negative
  Noise → Very Negative
  Packaging → Positive
  Build Quality → Neutral

Uses a rule-based + transformer hybrid approach:
- Rule-based aspect extraction via keyword matching
- Sentiment scoring via transformers (Cardiff NLP twitter-roberta)
"""
import re
from typing import Any, Dict, List, Optional, Tuple
from collections import defaultdict

import structlog
from transformers import pipeline, AutoTokenizer, AutoModelForSequenceClassification
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models.review import Review, ReviewStatus
from app.models.theme import Theme
from app.models.aspect import Aspect

logger = structlog.get_logger(__name__)

# Aspect taxonomy — maps canonical name → trigger keywords
ASPECT_TAXONOMY: Dict[str, List[str]] = {
    "motor": ["motor", "engine", "rpm", "rotation", "rotor"],
    "noise": ["noise", "sound", "loud", "silent", "quiet", "vibrat", "rattl", "hum"],
    "speed": ["speed", "fast", "slow", "rpm", "fan speed", "high speed", "low speed"],
    "heating": ["heat", "hot", "overheat", "temperature", "warm", "burn", "fire"],
    "build_quality": ["build", "quality", "material", "plastic", "metal", "sturdy", "flimsy", "finish"],
    "packaging": ["packag", "box", "wrap", "deliver", "ship", "transit", "damage"],
    "installation": ["install", "mount", "fit", "setup", "assemble", "wiring"],
    "remote_control": ["remote", "control", "button", "sensor", "response", "switch"],
    "energy_efficiency": ["energy", "electric", "power", "consumption", "bill", "watt", "unit"],
    "after_sales_service": ["service", "warranty", "repair", "technician", "support", "helpline", "complaint"],
    "value_for_money": ["price", "value", "worth", "expensive", "cheap", "cost", "money"],
    "design_aesthetics": ["design", "look", "color", "appearance", "style", "aesthetic", "beautiful", "ugly"],
    "durability": ["last", "durable", "long", "break", "broke", "defect", "fail", "year"],
    "performance": ["perform", "efficient", "effective", "work", "function", "output"],
}

# Sentiment label mapping from model output
SENTIMENT_MAP = {
    "LABEL_0": "negative",
    "LABEL_1": "neutral",
    "LABEL_2": "positive",
    "negative": "negative",
    "neutral": "neutral",
    "positive": "positive",
}

SENTIMENT_SCORE_MAP = {
    "very_negative": -1.0,
    "negative": -0.5,
    "neutral": 0.0,
    "positive": 0.5,
    "very_positive": 1.0,
}

# Intensifiers and negators for score amplification
INTENSIFIERS = {"very", "extremely", "highly", "absolutely", "totally", "completely", "terrible", "excellent"}
NEGATORS = {"not", "never", "no", "without", "barely", "hardly", "isn't", "doesn't", "wasn't"}


class AspectSentimentAgent(BaseAgent):
    """
    Extracts per-aspect sentiment from each review.
    Assigns sentiment at aspect granularity, not overall.
    Updates Aspect table aggregates.
    """

    agent_name = "aspect_sentiment_agent"

    def __init__(self, db: AsyncSession):
        super().__init__(db)
        self._sentiment_pipeline = None

    def _get_pipeline(self):
        """Lazy-load sentiment pipeline (heavy model)."""
        if self._sentiment_pipeline is None:
            # Cardiff NLP's RoBERTa trained on tweets — good for short review sentences
            self._sentiment_pipeline = pipeline(
                "sentiment-analysis",
                model="cardiffnlp/twitter-roberta-base-sentiment-latest",
                tokenizer="cardiffnlp/twitter-roberta-base-sentiment-latest",
                max_length=512,
                truncation=True,
                device=-1,  # CPU; set to 0 for GPU
            )
        return self._sentiment_pipeline

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Process aspect sentiment for reviews of a product.
        input_data: {"product_id": str} or {"review_ids": list[str]}
        """
        product_id = input_data.get("product_id")
        review_ids = input_data.get("review_ids")

        log = self.logger.bind(trace_id=trace_id, product_id=product_id)

        # Fetch reviews
        if review_ids:
            stmt = select(Review).where(Review.id.in_(review_ids))
        else:
            stmt = select(Review).where(
                Review.product_id == product_id,
                Review.status == ReviewStatus.PENDING,
                Review.is_spam == False,
                Review.cleaned_text.isnot(None),
            )

        result = await self.db.execute(stmt)
        reviews: List[Review] = result.scalars().all()

        if not reviews:
            return {"reviews_processed": 0, "aspects_found": 0}

        log.info("aspect_agent.start", review_count=len(reviews))

        # Aggregate per-aspect results across all reviews for this product
        aspect_aggregates: Dict[str, Dict] = defaultdict(lambda: {
            "positive": [], "negative": [], "neutral": [],
            "scores": [], "all_excerpts_positive": [], "all_excerpts_negative": [],
        })

        for review in reviews:
            text = review.translated_text or review.cleaned_text or ""
            review_aspects = self._extract_aspects_from_review(text)
            review.aspects = {asp: data["sentiment"] for asp, data in review_aspects.items()}

            # Calculate overall sentiment from aspect average
            if review_aspects:
                avg_score = sum(SENTIMENT_SCORE_MAP.get(v["sentiment"], 0) for v in review_aspects.values()) / len(review_aspects)
                review.overall_sentiment_score = avg_score
                review.overall_sentiment = self._score_to_label(avg_score)
            else:
                # Fallback to full-text sentiment
                full_sent = self._get_text_sentiment(text)
                review.overall_sentiment = full_sent["label"]
                review.overall_sentiment_score = full_sent["score"]

            # Aggregate per aspect
            for aspect_name, aspect_data in review_aspects.items():
                sentiment = aspect_data["sentiment"]
                score = SENTIMENT_SCORE_MAP.get(sentiment, 0)
                aspect_aggregates[aspect_name]["scores"].append(score)
                aspect_aggregates[aspect_name][sentiment.replace("very_", "")].append(review.id)
                if sentiment in ("positive", "very_positive") and aspect_data.get("excerpt"):
                    aspect_aggregates[aspect_name]["all_excerpts_positive"].append(aspect_data["excerpt"])
                elif sentiment in ("negative", "very_negative") and aspect_data.get("excerpt"):
                    aspect_aggregates[aspect_name]["all_excerpts_negative"].append(aspect_data["excerpt"])

        # Find primary theme for each product to link aspects
        theme_result = await self.db.execute(
            select(Theme).where(Theme.product_id == product_id).limit(1)
        )
        primary_theme = theme_result.scalar_one_or_none()

        aspects_saved = 0
        for aspect_name, agg in aspect_aggregates.items():
            scores = agg["scores"]
            if not scores:
                continue

            avg_score = sum(scores) / len(scores)
            sentiment_label = self._score_to_label(avg_score)
            confidence = 1.0 - (max(scores) - min(scores)) / 2 if len(scores) > 1 else 0.7

            pos_count = len(agg["positive"])
            neg_count = len(agg["negative"])
            neu_count = len(agg["neutral"])
            total = pos_count + neg_count + neu_count

            # Upsert aspect
            existing = await self._find_aspect(product_id, aspect_name, primary_theme)
            if existing:
                existing.sentiment = sentiment_label
                existing.sentiment_score = avg_score
                existing.confidence = confidence
                existing.positive_count = pos_count
                existing.negative_count = neg_count
                existing.neutral_count = neu_count
                existing.total_mentions = total
                existing.sample_positive = agg["all_excerpts_positive"][:3]
                existing.sample_negative = agg["all_excerpts_negative"][:3]
            else:
                aspect = Aspect(
                    theme_id=primary_theme.id if primary_theme else None,
                    product_id=product_id,
                    aspect_name=aspect_name,
                    sentiment=sentiment_label,
                    sentiment_score=avg_score,
                    confidence=confidence,
                    positive_count=pos_count,
                    negative_count=neg_count,
                    neutral_count=neu_count,
                    total_mentions=total,
                    sample_positive=agg["all_excerpts_positive"][:3],
                    sample_negative=agg["all_excerpts_negative"][:3],
                )
                self.db.add(aspect)
                aspects_saved += 1

        await self.db.flush()
        log.info("aspect_agent.complete", aspects_saved=aspects_saved)
        return {
            "reviews_processed": len(reviews),
            "aspects_found": len(aspect_aggregates),
            "aspects_saved": aspects_saved,
        }

    def _extract_aspects_from_review(self, text: str) -> Dict[str, Dict]:
        """
        Extract mentioned aspects and their sentiment from review text.
        Uses sentence-level extraction: find sentences mentioning each aspect.
        """
        results = {}
        sentences = self._split_sentences(text)

        for aspect, triggers in ASPECT_TAXONOMY.items():
            relevant_sentences = []
            for sentence in sentences:
                sentence_lower = sentence.lower()
                if any(trigger in sentence_lower for trigger in triggers):
                    relevant_sentences.append(sentence)

            if not relevant_sentences:
                continue

            # Analyze sentiment of relevant sentences
            combined = " ".join(relevant_sentences[:3])
            sentiment_result = self._get_text_sentiment(combined)
            base_label = sentiment_result["label"]
            base_score = sentiment_result["score"]

            # Amplify with intensifiers/negators
            final_label = self._apply_modifiers(combined, base_label, base_score)
            results[aspect] = {
                "sentiment": final_label,
                "excerpt": relevant_sentences[0][:200] if relevant_sentences else None,
                "mentions": len(relevant_sentences),
            }

        return results

    def _get_text_sentiment(self, text: str) -> Dict:
        """Run transformer sentiment on text. Returns {label, score}."""
        try:
            pipeline = self._get_pipeline()
            result = pipeline(text[:512])[0]
            label = SENTIMENT_MAP.get(result["label"], "neutral")
            return {"label": label, "score": result["score"]}
        except Exception:
            # Fallback to rule-based
            return self._rule_based_sentiment(text)

    def _rule_based_sentiment(self, text: str) -> Dict:
        """Simple rule-based fallback sentiment."""
        positive = ["good", "great", "excellent", "perfect", "love", "amazing", "best", "happy"]
        negative = ["bad", "terrible", "worst", "hate", "broken", "damaged", "useless", "noise"]
        text_lower = text.lower()
        pos = sum(1 for w in positive if w in text_lower)
        neg = sum(1 for w in negative if w in text_lower)
        if pos > neg:
            return {"label": "positive", "score": 0.7}
        elif neg > pos:
            return {"label": "negative", "score": 0.7}
        return {"label": "neutral", "score": 0.5}

    def _apply_modifiers(self, text: str, base_label: str, score: float) -> str:
        """Amplify sentiment label using intensifiers and negators."""
        text_lower = text.lower()
        words = text_lower.split()

        has_intensifier = any(w in INTENSIFIERS for w in words)
        has_negator = any(w in NEGATORS for w in words)

        if has_negator:
            # Flip sentiment
            if base_label == "positive":
                return "negative"
            elif base_label == "negative":
                return "positive"

        if has_intensifier:
            if base_label == "positive":
                return "very_positive"
            elif base_label == "negative":
                return "very_negative"

        return base_label

    def _score_to_label(self, score: float) -> str:
        """Convert numeric score to sentiment label."""
        if score >= 0.7:
            return "very_positive"
        elif score >= 0.2:
            return "positive"
        elif score >= -0.2:
            return "neutral"
        elif score >= -0.7:
            return "negative"
        return "very_negative"

    def _split_sentences(self, text: str) -> List[str]:
        """Split text into sentences."""
        sentences = re.split(r"[.!?]+", text)
        return [s.strip() for s in sentences if len(s.strip()) > 5]

    async def _find_aspect(self, product_id: str, aspect_name: str, theme: Optional[Theme]) -> Optional[Aspect]:
        """Find existing aspect record."""
        stmt = select(Aspect).where(
            Aspect.product_id == product_id,
            Aspect.aspect_name == aspect_name,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
