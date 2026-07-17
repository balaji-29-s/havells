"""
Aspect Sentiment Agent
Responsibility: Detect sentiment PER ASPECT — not overall.
Uses rule-based aspect extraction + lazy-loaded sentiment pipeline.

Example output:
  Motor → Negative
  Noise → Very Negative
  Packaging → Positive
"""
import re
from typing import Any, Dict, List, Optional
from collections import defaultdict

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models.review import Review, ReviewStatus
from app.models.theme import Theme
from app.models.aspect import Aspect

logger = structlog.get_logger(__name__)

# Aspect taxonomy
ASPECT_TAXONOMY: Dict[str, List[str]] = {
    "motor": ["motor", "engine", "rpm", "rotation", "rotor"],
    "noise": ["noise", "sound", "loud", "silent", "quiet", "vibrat", "rattl", "hum"],
    "speed": ["speed", "fast", "slow", "rpm", "fan speed"],
    "heating": ["heat", "hot", "overheat", "temperature", "warm", "burn"],
    "build_quality": ["build", "quality", "material", "plastic", "metal", "sturdy", "flimsy"],
    "packaging": ["packag", "box", "wrap", "deliver", "ship", "transit", "damage"],
    "installation": ["install", "mount", "fit", "setup", "assemble", "wiring"],
    "remote_control": ["remote", "control", "button", "sensor", "response", "switch"],
    "energy_efficiency": ["energy", "electric", "power", "consumption", "bill", "watt"],
    "after_sales_service": ["service", "warranty", "repair", "technician", "support"],
    "value_for_money": ["price", "value", "worth", "expensive", "cheap", "cost"],
    "design_aesthetics": ["design", "look", "color", "appearance", "style"],
    "durability": ["last", "durable", "long", "break", "broke", "defect", "fail"],
    "performance": ["perform", "efficient", "effective", "work", "function"],
}

SENTIMENT_SCORE_MAP = {
    "very_positive": 1.0, "positive": 0.5,
    "neutral": 0.0, "negative": -0.5, "very_negative": -1.0,
}

_sentiment_pipeline = None


def get_sentiment_pipeline():
    """Lazy-load sentiment pipeline. Uses GPU if available."""
    global _sentiment_pipeline
    if _sentiment_pipeline is None:
        try:
            import torch
            from transformers import pipeline as hf_pipeline
            device = 0 if torch.cuda.is_available() else -1
            logger.info("aspect_agent.loading_sentiment_model", device=device)
            _sentiment_pipeline = hf_pipeline(
                "sentiment-analysis",
                model="cardiffnlp/twitter-roberta-base-sentiment-latest",
                max_length=512,
                truncation=True,
                device=device,
            )
            logger.info("aspect_agent.model_ready", device=device)
        except Exception as e:
            logger.warning("aspect_agent.model_unavailable", error=str(e))
            _sentiment_pipeline = "fallback"
    return _sentiment_pipeline


class AspectSentimentAgent(BaseAgent):
    agent_name = "aspect_sentiment_agent"

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        product_id = input_data.get("product_id")
        review_ids = input_data.get("review_ids")
        log = self.logger.bind(trace_id=trace_id, product_id=product_id)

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

        aspect_aggregates: Dict[str, Dict] = defaultdict(lambda: {
            "positive": [], "negative": [], "neutral": [],
            "scores": [], "all_excerpts_positive": [], "all_excerpts_negative": [],
        })

        for review in reviews:
            text = review.translated_text or review.cleaned_text or ""
            review_aspects = self._extract_aspects_from_review(text)
            review.aspects = {asp: data["sentiment"] for asp, data in review_aspects.items()}

            if review_aspects:
                avg_score = sum(SENTIMENT_SCORE_MAP.get(v["sentiment"], 0)
                                for v in review_aspects.values()) / len(review_aspects)
                review.overall_sentiment_score = avg_score
                review.overall_sentiment = self._score_to_label(avg_score)
            else:
                full_sent = self._get_text_sentiment(text)
                review.overall_sentiment = full_sent["label"]
                review.overall_sentiment_score = full_sent["score_val"]

            for aspect_name, aspect_data in review_aspects.items():
                sentiment = aspect_data["sentiment"]
                score = SENTIMENT_SCORE_MAP.get(sentiment, 0)
                aspect_aggregates[aspect_name]["scores"].append(score)
                bucket = sentiment.replace("very_", "")
                if bucket in aspect_aggregates[aspect_name]:
                    aspect_aggregates[aspect_name][bucket].append(review.id)
                excerpt = aspect_data.get("excerpt", "")
                if sentiment in ("positive", "very_positive") and excerpt:
                    aspect_aggregates[aspect_name]["all_excerpts_positive"].append(excerpt)
                elif sentiment in ("negative", "very_negative") and excerpt:
                    aspect_aggregates[aspect_name]["all_excerpts_negative"].append(excerpt)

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
            confidence = max(0.0, 1.0 - (max(scores) - min(scores)) / 2) if len(scores) > 1 else 0.7
            pos_count = len(agg["positive"])
            neg_count = len(agg["negative"])
            neu_count = len(agg["neutral"])
            total = pos_count + neg_count + neu_count

            existing = await self._find_aspect(product_id, aspect_name)
            if existing:
                existing.sentiment = sentiment_label
                existing.sentiment_score = avg_score
                existing.confidence = confidence
                existing.positive_count = pos_count
                existing.negative_count = neg_count
                existing.neutral_count = neu_count
                existing.total_mentions = total
            else:
                asp = Aspect(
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
                self.db.add(asp)
                aspects_saved += 1

        await self.db.flush()
        return {"reviews_processed": len(reviews), "aspects_found": len(aspect_aggregates)}

    def _extract_aspects_from_review(self, text: str) -> Dict[str, Dict]:
        results = {}
        sentences = self._split_sentences(text)
        for aspect, triggers in ASPECT_TAXONOMY.items():
            relevant = [s for s in sentences
                        if any(t in s.lower() for t in triggers)]
            if not relevant:
                continue
            combined = " ".join(relevant[:3])
            sent = self._get_text_sentiment(combined)
            final_label = self._apply_modifiers(combined, sent["label"])
            results[aspect] = {
                "sentiment": final_label,
                "excerpt": relevant[0][:200] if relevant else None,
            }
        return results

    def _get_text_sentiment(self, text: str) -> Dict:
        pipeline = get_sentiment_pipeline()
        if pipeline == "fallback" or pipeline is None:
            return self._rule_based_sentiment(text)
        try:
            result = pipeline(text[:512])[0]
            label_map = {
                "LABEL_0": "negative", "LABEL_1": "neutral", "LABEL_2": "positive",
                "negative": "negative", "neutral": "neutral", "positive": "positive",
            }
            label = label_map.get(result["label"], "neutral")
            score_map = {"positive": 0.5, "neutral": 0.0, "negative": -0.5}
            return {"label": label, "score_val": score_map.get(label, 0.0)}
        except Exception:
            return self._rule_based_sentiment(text)

    def _rule_based_sentiment(self, text: str) -> Dict:
        pos = sum(1 for w in ["good", "great", "excellent", "perfect", "love", "amazing", "best"]
                  if w in text.lower())
        neg = sum(1 for w in ["bad", "terrible", "worst", "hate", "broken", "noise", "useless"]
                  if w in text.lower())
        if pos > neg:
            return {"label": "positive", "score_val": 0.5}
        elif neg > pos:
            return {"label": "negative", "score_val": -0.5}
        return {"label": "neutral", "score_val": 0.0}

    def _apply_modifiers(self, text: str, base_label: str) -> str:
        words = text.lower().split()
        intensifiers = {"very", "extremely", "highly", "absolutely", "terrible", "excellent"}
        negators = {"not", "never", "no", "barely", "hardly", "isn't", "doesn't"}
        if any(w in negators for w in words):
            return "positive" if base_label == "negative" else "negative"
        if any(w in intensifiers for w in words):
            return f"very_{base_label}" if base_label in ("positive", "negative") else base_label
        return base_label

    def _score_to_label(self, score: float) -> str:
        if score >= 0.7: return "very_positive"
        elif score >= 0.2: return "positive"
        elif score >= -0.2: return "neutral"
        elif score >= -0.7: return "negative"
        return "very_negative"

    def _split_sentences(self, text: str) -> List[str]:
        sentences = re.split(r"[.!?]+", text)
        return [s.strip() for s in sentences if len(s.strip()) > 5]

    async def _find_aspect(self, product_id: str, aspect_name: str) -> Optional[Aspect]:
        stmt = select(Aspect).where(
            Aspect.product_id == product_id,
            Aspect.aspect_name == aspect_name,
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
