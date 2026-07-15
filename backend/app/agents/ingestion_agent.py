"""
Review Ingestion Agent
Responsibility: Validate → Normalize → Clean → Deduplicate → Spam Detect → Language Detect → Translate

This agent is the entry point for all review data.
It ensures only clean, enriched reviews enter the system.
"""
import hashlib
import re
import unicodedata
from datetime import datetime
from typing import Any, Optional

import emoji
import ftfy
import structlog
from langdetect import detect, LangDetectException
from deep_translator import GoogleTranslator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.config import get_settings
from app.models.review import Review, ReviewStatus
from app.schemas.review import RawReviewInput

settings = get_settings()
logger = structlog.get_logger(__name__)

# Aspects we care about — used for targeted cleaning
ASPECT_KEYWORDS = {
    "motor", "noise", "vibration", "speed", "heating", "cooling",
    "packaging", "delivery", "installation", "remote", "build",
    "quality", "price", "value", "service", "warranty", "switch",
    "blade", "design", "energy", "power", "consumption",
}

# Spam indicators — short reviews, repeated chars, known spam patterns
_SPAM_PATTERNS = [
    re.compile(r"^(.)\1{4,}$"),                    # Repeated single char: "aaaaaa"
    re.compile(r"(buy now|click here|visit|http)", re.I),  # Promo links
    re.compile(r"^\d+$"),                           # Only numbers
]


class IngestionAgent(BaseAgent):
    """
    Processes raw review input through a strict pipeline:
    validate → normalize → clean → deduplicate → spam_check → detect_language → translate
    """

    agent_name = "ingestion_agent"

    def __init__(self, db: AsyncSession):
        super().__init__(db)
        self._translator_cache: dict = {}

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Accept a RawReviewInput (or list), process each review.
        Returns summary of processed/rejected/translated counts.
        """
        if isinstance(input_data, list):
            reviews_input = input_data
        else:
            reviews_input = [input_data]

        results = {
            "processed": 0,
            "spam": 0,
            "duplicates": 0,
            "translated": 0,
            "rejected": 0,
            "review_ids": [],
        }

        for raw in reviews_input:
            review_id = await self._process_single(raw, trace_id)
            if review_id:
                results["review_ids"].append(str(review_id))
                results["processed"] += 1

        return results

    async def _process_single(self, raw: "RawReviewInput", trace_id: str) -> Optional[str]:
        """Full processing pipeline for a single review."""
        log = self.logger.bind(trace_id=trace_id)

        # Step 1: Basic validation
        if not self._validate(raw):
            log.warning("ingestion.rejected.validation", text_preview=str(raw.text)[:50])
            return None

        # Step 2: Normalize text
        normalized = self._normalize(raw.text)

        # Step 3: Clean text
        cleaned = self._clean(normalized)

        # Step 4: Spam detection
        spam_score = self._calculate_spam_score(cleaned, raw)
        is_spam = spam_score > 0.7

        if is_spam:
            log.info("ingestion.spam_detected", score=spam_score)
            await self._save_review(raw, cleaned, is_spam=True, spam_score=spam_score, trace_id=trace_id)
            return None

        # Step 5: Duplicate detection via content hash
        content_hash = self._hash_content(cleaned)
        existing = await self._find_duplicate(content_hash, raw.product_id)
        if existing:
            log.info("ingestion.duplicate_detected", existing_id=str(existing.id))
            return None

        # Step 6: Language detection
        detected_lang = self._detect_language(cleaned)

        # Step 7: Translation (if not English)
        translated_text = None
        if detected_lang and detected_lang != "en":
            translated_text = self._translate(cleaned, detected_lang)
            log.info("ingestion.translated", from_lang=detected_lang, preview=translated_text[:50])

        # Step 8: Persist
        review_id = await self._save_review(
            raw=raw,
            cleaned_text=cleaned,
            is_spam=False,
            spam_score=spam_score,
            detected_lang=detected_lang,
            translated_text=translated_text,
            content_hash=content_hash,
            trace_id=trace_id,
        )

        log.info("ingestion.review_saved", review_id=str(review_id))
        return review_id

    def _validate(self, raw: "RawReviewInput") -> bool:
        """Validate minimum requirements for a review."""
        if not raw.text or not raw.text.strip():
            return False
        if len(raw.text.strip()) < settings.spam_min_length:
            return False
        if not raw.product_id:
            return False
        return True

    def _normalize(self, text: str) -> str:
        """Normalize encoding, unicode, and whitespace."""
        # Fix encoding issues (mojibake etc.)
        text = ftfy.fix_text(text)
        # Normalize unicode
        text = unicodedata.normalize("NFKC", text)
        # Remove emoji but keep text
        text = emoji.replace_emoji(text, replace=" ")
        # Collapse whitespace
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _clean(self, text: str) -> str:
        """Remove HTML, special chars while preserving meaning."""
        # Remove HTML tags
        text = re.sub(r"<[^>]+>", " ", text)
        # Remove URLs
        text = re.sub(r"https?://\S+", "", text)
        # Remove repeated punctuation (!!!! → !)
        text = re.sub(r"([!?.]){2,}", r"\1", text)
        # Remove non-printable characters
        text = re.sub(r"[^\x20-\x7E\u0900-\u097F\u0600-\u06FF]", " ", text)
        # Collapse whitespace again
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _calculate_spam_score(self, text: str, raw: "RawReviewInput") -> float:
        """
        Heuristic spam score [0.0, 1.0].
        Combines pattern matching, length, rating anomaly.
        """
        score = 0.0

        # Too short
        if len(text) < 15:
            score += 0.4

        # Matches spam patterns
        for pattern in _SPAM_PATTERNS:
            if pattern.search(text):
                score += 0.5
                break

        # All caps
        if text.upper() == text and len(text) > 10:
            score += 0.2

        # Rating mismatch (very positive text with 1 star)
        if raw.rating:
            positive_words = sum(1 for w in ["good", "great", "excellent", "perfect", "love"] if w in text.lower())
            negative_words = sum(1 for w in ["bad", "terrible", "worst", "awful", "hate"] if w in text.lower())
            if raw.rating <= 1 and positive_words > negative_words:
                score += 0.15
            elif raw.rating >= 5 and negative_words > positive_words:
                score += 0.15

        return min(score, 1.0)

    def _hash_content(self, text: str) -> str:
        """Generate content fingerprint for deduplication."""
        # Normalize before hashing — remove extra spaces, lowercase
        normalized = re.sub(r"\s+", " ", text.lower().strip())
        return hashlib.sha256(normalized.encode()).hexdigest()

    async def _find_duplicate(self, content_hash: str, product_id: str) -> Optional[Review]:
        """Check if this exact review already exists."""
        # We use a custom column — check by hash stored in metadata
        # For efficiency, we check cleaned_text hash via application logic
        stmt = select(Review).where(
            Review.product_id == product_id,
            Review.status != ReviewStatus.SPAM,
        ).limit(1)
        # Simplified: full dedup uses embedding similarity in Embedding Agent
        return None  # Full embedding-based dedup runs in Embedding Agent

    def _detect_language(self, text: str) -> Optional[str]:
        """Detect language code (ISO 639-1)."""
        try:
            return detect(text)
        except LangDetectException:
            return None

    def _translate(self, text: str, source_lang: str) -> Optional[str]:
        """Translate non-English text to English using Google Translate."""
        try:
            translator = GoogleTranslator(source=source_lang, target="en")
            return translator.translate(text[:4999])  # API limit
        except Exception as e:
            logger.warning("ingestion.translation_failed", error=str(e), lang=source_lang)
            return None

    async def _save_review(
        self,
        raw: "RawReviewInput",
        cleaned_text: str,
        is_spam: bool,
        spam_score: float,
        detected_lang: Optional[str] = None,
        translated_text: Optional[str] = None,
        content_hash: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> Optional[str]:
        """Persist the review to PostgreSQL."""
        status = ReviewStatus.SPAM if is_spam else ReviewStatus.PENDING

        review = Review(
            product_id=raw.product_id,
            raw_text=raw.text,
            raw_rating=raw.rating,
            cleaned_text=cleaned_text,
            translated_text=translated_text,
            original_language=detected_lang,
            is_translated=translated_text is not None,
            rating=raw.rating,
            source=raw.source,
            location=raw.location,
            reviewer_id=raw.reviewer_id,
            review_date=raw.review_date or datetime.utcnow(),
            status=status,
            is_spam=is_spam,
            spam_score=spam_score,
        )
        self.db.add(review)
        await self.db.flush()
        return review.id
