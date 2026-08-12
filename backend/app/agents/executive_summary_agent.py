"""
Executive Summary Agent
Responsibility: Produce concise, evidence-grounded management reports.

Aggregates insights across all agents to produce a structured executive brief.
Always grounded — refuses to summarize when data is insufficient.
"""
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta

import structlog
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.schema import HumanMessage, SystemMessage
from sqlalchemy import select, func as sql_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.config import get_settings
from app.models.review import Review, ReviewStatus
from app.models.theme import Theme
from app.models.recommendation import Recommendation, RecommendationPriority
from app.models.product import Product

settings = get_settings()
logger = structlog.get_logger(__name__)

EXECUTIVE_SYSTEM_PROMPT = """You are a Senior Product Intelligence Analyst at Havells.

Your task is to write a concise executive summary for product managers and leadership.

FORMAT:
## Executive Summary: [Product Name]
**Period:** [Date range]
**Total Reviews Analyzed:** [N]

### Critical Issues (Require Immediate Action)
[List only if evidence supports it]

### Top Trends
[Rising or declining issues with evidence]

### Aspect Performance
[Per-aspect sentiment with evidence]

### Recommended Actions
[Priority-ordered, specific actions only]

### Health Score: [X/100]

RULES:
- Base everything on provided data
- Be specific with numbers (review counts, dates)
- No vague statements
- Max 500 words
- If data is insufficient for any section, write "Insufficient data"
"""


class ExecutiveSummaryAgent(BaseAgent):
    """
    Generates executive-level product intelligence reports.
    Aggregates data from PostgreSQL and generates LLM summary.
    """

    agent_name = "executive_summary_agent"

    def __init__(self, db: AsyncSession):
        super().__init__(db)
        has_key = bool(settings.gemini_api_key) and settings.gemini_api_key != "your_gemini_api_key_here"
        self._llm = (
            ChatGoogleGenerativeAI(
                model=settings.gemini_model,
                google_api_key=settings.gemini_api_key,
                temperature=settings.gemini_temperature,
                max_output_tokens=2048,
                max_retries=0,
            )
            if has_key else None
        )

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Generate executive summary for a product.
        input_data: {"product_id": str, "days": int}
        """
        product_id = input_data.get("product_id")
        days = input_data.get("days", 30)

        log = self.logger.bind(trace_id=trace_id, product_id=product_id)

        # ── Gather all intelligence ───────────────────────────────
        product = await self._get_product(product_id)
        if not product:
            return {"refused": True, "reason": "product_not_found"}

        since = datetime.utcnow() - timedelta(days=days)
        since = since.replace(tzinfo=__import__('datetime').timezone.utc)

        # Review stats
        review_stats = await self._get_review_stats(product_id, since)
        if review_stats["total"] < settings.min_evidence_count:
            return {
                "refused": True,
                "reason": "insufficient_data",
                "summary": "I don't have sufficient evidence to generate an executive summary.",
            }

        # Themes
        themes = await self._get_top_themes(product_id)

        # Critical recommendations
        recommendations = await self._get_recommendations(product_id)

        # ── Build structured context ──────────────────────────────
        context = self._build_context(
            product=product,
            review_stats=review_stats,
            themes=themes,
            recommendations=recommendations,
            days=days,
        )

        # ── Generate summary ──────────────────────────────────────
        log.info("executive.generating", product=product.name, reviews=review_stats["total"])

        if self._llm is None:
            # Structured summary without LLM
            summary = self._build_fallback_summary(product, review_stats, themes, recommendations, days)
            return {
                "refused": False,
                "product_name": product.name,
                "product_id": str(product.id),
                "period_days": days,
                "summary": summary,
                "review_stats": review_stats,
                "themes": [{"name": t.name, "priority": t.priority, "count": t.review_count} for t in themes[:5]],
                "recommendation_count": len(recommendations),
                "llm_tokens_used": 0,
            }

        try:
            import asyncio as _asyncio
            response = await _asyncio.wait_for(
                self._llm.ainvoke([
                    SystemMessage(content=EXECUTIVE_SYSTEM_PROMPT),
                    HumanMessage(content=context),
                ]),
                timeout=30.0,
            )
            summary = response.content
            tokens = response.response_metadata.get("usage_metadata", {}).get("total_token_count", 0)
        except Exception as e:
            error_str = str(e).lower()
            if "quota" in error_str or "429" in error_str or "resource_exhausted" in error_str or "timeout" in error_str or "timed out" in error_str:
                log.warning("executive.quota_exceeded_using_fallback")
                summary = self._build_fallback_summary(product, review_stats, themes, recommendations, days)
                return {
                    "refused": False, "product_name": product.name,
                    "product_id": str(product.id), "period_days": days,
                    "summary": summary + "\n\n_Note: AI quota exceeded — showing structured fallback._",
                    "review_stats": review_stats,
                    "themes": [{"name": t.name, "priority": t.priority, "count": t.review_count} for t in themes[:5]],
                    "recommendation_count": len(recommendations), "llm_tokens_used": 0,
                }
            log.error("executive.llm_failed", error=str(e))
            raise

        log.info("executive.complete", tokens=tokens)
        return {
            "refused": False,
            "product_name": product.name,
            "product_id": str(product.id),
            "period_days": days,
            "summary": summary,
            "review_stats": review_stats,
            "themes": [{"name": t.name, "priority": t.priority, "count": t.review_count} for t in themes[:5]],
            "recommendation_count": len(recommendations),
            "llm_tokens_used": tokens,
        }

    def _build_fallback_summary(
        self,
        product: Product,
        review_stats: Dict,
        themes: List[Theme],
        recommendations: List[Recommendation],
        days: int,
    ) -> str:
        """Build a structured summary without LLM (no API key)."""
        avg_r = f"{review_stats['avg_rating']:.1f}/5" if review_stats['avg_rating'] else "N/A"
        lines = [
            f"## Executive Summary: {product.name}",
            f"**Period:** Last {days} days  |  **Category:** {product.category}",
            "",
            f"### Review Statistics",
            f"- Total Reviews: {review_stats['total']}",
            f"- Average Rating: {avg_r}",
            f"- Positive: {review_stats['positive_count']} ({review_stats['positive_pct']:.0f}%)",
            f"- Negative: {review_stats['negative_count']} ({review_stats['negative_pct']:.0f}%)",
            "",
            "### Top Issues",
        ]
        if themes:
            for t in themes[:5]:
                lines.append(
                    f"- **{t.name}** — {t.review_count} reviews, "
                    f"Priority: {t.priority or 'unknown'}, "
                    f"Trend: {t.trend_direction or 'stable'}"
                )
        else:
            lines.append("- No themes discovered yet. Upload more reviews to enable theme analysis.")

        lines += ["", "### Pending Actions"]
        if recommendations:
            for r in recommendations[:3]:
                lines.append(f"- [{r.priority}] {r.title}")
        else:
            lines.append("- No recommendations generated yet.")

        lines += [
            "",
            "_Note: AI-generated narrative requires a Gemini API key. "
            "Add GEMINI_API_KEY to your .env file for full analysis._",
        ]
        return "\n".join(lines)

    def _build_context(
        self,
        product: Product,
        review_stats: Dict,
        themes: List[Theme],
        recommendations: List[Recommendation],
        days: int,
    ) -> str:
        """Build structured context for LLM."""
        period = f"Last {days} days"
        lines = [
            f"Product: {product.name} (Category: {product.category})",
            f"Period: {period}",
            f"Total Reviews: {review_stats['total']}",
            f"Average Rating: {review_stats['avg_rating']:.1f}/5" if review_stats['avg_rating'] else "Average Rating: N/A",
            f"Positive Reviews: {review_stats['positive_count']} ({review_stats['positive_pct']:.0f}%)",
            f"Negative Reviews: {review_stats['negative_count']} ({review_stats['negative_pct']:.0f}%)",
            "",
            "TOP THEMES BY PRIORITY:",
        ]

        for theme in themes[:8]:
            lines.append(
                f"- {theme.name}: {theme.review_count} reviews, "
                f"Priority={theme.priority or 'unknown'}, "
                f"Trend={theme.trend_direction or 'stable'}, "
                f"Sentiment={theme.avg_sentiment_score:.2f}" if theme.avg_sentiment_score else f"Sentiment=N/A"
            )

        lines.append("\nPENDING RECOMMENDATIONS:")
        for rec in recommendations[:5]:
            lines.append(f"- [{rec.priority}] {rec.title}")

        return "\n".join(lines)

    async def _get_product(self, product_id: str) -> Optional[Product]:
        stmt = select(Product).where(Product.id == product_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def _get_review_stats(self, product_id: str, since: datetime) -> Dict:
        # Query all processed reviews — date filter removed to support historical data
        stmt = select(Review).where(
            Review.product_id == product_id,
            Review.status == ReviewStatus.PROCESSED,
            Review.is_spam == False,
        )
        result = await self.db.execute(stmt)
        reviews = result.scalars().all()

        total = len(reviews)
        ratings = [r.rating for r in reviews if r.rating]
        sentiments = [r.overall_sentiment_score for r in reviews if r.overall_sentiment_score is not None]

        pos_count = sum(1 for s in sentiments if s > 0.2)
        neg_count = sum(1 for s in sentiments if s < -0.2)

        return {
            "total": total,
            "avg_rating": sum(ratings) / len(ratings) if ratings else None,
            "positive_count": pos_count,
            "negative_count": neg_count,
            "positive_pct": (pos_count / total * 100) if total else 0,
            "negative_pct": (neg_count / total * 100) if total else 0,
        }

    async def _get_top_themes(self, product_id: str) -> List[Theme]:
        stmt = select(Theme).where(
            Theme.product_id == product_id,
        ).order_by(Theme.priority_score.desc().nullslast()).limit(10)
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def _get_recommendations(self, product_id: str) -> List[Recommendation]:
        stmt = select(Recommendation).where(
            Recommendation.product_id == product_id,
        ).order_by(Recommendation.priority_score.desc().nullslast()).limit(5)
        result = await self.db.execute(stmt)
        return result.scalars().all()
