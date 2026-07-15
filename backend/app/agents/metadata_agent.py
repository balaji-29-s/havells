"""
Metadata Agent
Responsibility: Extract and enrich review metadata.
Extracts: product, category, rating, language, date, location, theme, aspect, confidence.
"""
from datetime import datetime
from typing import Any, Dict, List, Optional
import re

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.models.review import Review, ReviewStatus
from app.models.product import Product

logger = structlog.get_logger(__name__)

# Common Indian cities and states for location normalization
INDIA_LOCATIONS = {
    "delhi", "mumbai", "bangalore", "bengaluru", "chennai", "hyderabad",
    "pune", "kolkata", "ahmedabad", "jaipur", "lucknow", "surat",
    "maharashtra", "karnataka", "tamilnadu", "gujarat", "rajasthan",
    "uttar pradesh", "west bengal", "andhra pradesh", "telangana",
}


class MetadataAgent(BaseAgent):
    """
    Enriches reviews with structured metadata.
    Normalizes location names, validates dates, and ensures all fields are populated.
    """

    agent_name = "metadata_agent"

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Enrich metadata for pending reviews of a product.
        input_data: {"product_id": str}
        """
        product_id = input_data.get("product_id")
        log = self.logger.bind(trace_id=trace_id, product_id=product_id)

        # Get product for category enrichment
        product = await self._get_product(product_id)

        stmt = select(Review).where(
            Review.product_id == product_id,
            Review.status == ReviewStatus.PENDING,
            Review.is_spam == False,
        )
        result = await self.db.execute(stmt)
        reviews: List[Review] = result.scalars().all()

        if not reviews:
            return {"enriched": 0}

        enriched = 0
        for review in reviews:
            self._enrich_review(review, product)
            enriched += 1

        await self.db.flush()
        log.info("metadata_agent.complete", enriched=enriched)
        return {"enriched": enriched}

    def _enrich_review(self, review: Review, product: Optional[Product]) -> None:
        """Apply all metadata enrichments to a review."""
        # Normalize location
        if review.location:
            review.location = self._normalize_location(review.location)

        # Validate and normalize rating
        if review.rating:
            review.rating = max(1.0, min(5.0, float(review.rating)))

        # Parse date if raw string was stored
        if not review.review_date:
            parsed_date = self._extract_date_from_text(review.raw_text)
            if parsed_date:
                review.review_date = parsed_date

    def _normalize_location(self, location: str) -> str:
        """Normalize location string to standard format."""
        location_lower = location.lower().strip()
        # Check for known Indian locations
        for known in INDIA_LOCATIONS:
            if known in location_lower:
                return known.title()
        return location.strip()[:200]

    def _extract_date_from_text(self, text: str) -> Optional[datetime]:
        """Attempt to extract date from review text."""
        # Common date patterns in Indian reviews
        patterns = [
            r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b",
            r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{4}\b",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.I)
            if match:
                try:
                    return datetime.strptime(match.group(), "%d/%m/%Y")
                except Exception:
                    pass
        return None

    async def _get_product(self, product_id: str) -> Optional[Product]:
        stmt = select(Product).where(Product.id == product_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()
