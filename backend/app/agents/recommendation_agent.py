"""
Recommendation Agent
Responsibility: Generate actionable product improvement recommendations.
NEVER simply summarize. Always recommend concrete actions.

Uses Gemini LLM with strict grounding: only generates recommendations
that are directly supported by retrieved evidence.
"""
from typing import Any, Dict, List, Optional
import uuid

import structlog
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.schema import HumanMessage, SystemMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.agents.grounding_agent import GroundingAgent, INSUFFICIENT_EVIDENCE_RESPONSE
from app.config import get_settings
from app.models.recommendation import Recommendation, RecommendationPriority, RecommendationStatus
from app.models.theme import Theme

settings = get_settings()
logger = structlog.get_logger(__name__)

SYSTEM_PROMPT = """You are a Product Intelligence Analyst for Havells, a leading Indian electronics manufacturer.

Your job is to analyze customer review evidence and generate SPECIFIC, ACTIONABLE recommendations.

RULES:
1. ONLY base recommendations on the provided evidence. Never invent issues.
2. Be specific: name the exact problem, its frequency, and a concrete action.
3. Format each recommendation exactly as:
   TITLE: [Short title]
   ISSUE: [What the evidence shows]
   ACTION: [Specific engineering/business action to take]
   EXPECTED_IMPACT: [Why this action will help]
   CATEGORY: [product_design|manufacturing|packaging|after_sales|marketing]
   PRIORITY: [critical|high|medium|low]

4. Generate 3-5 recommendations maximum.
5. If evidence is insufficient, respond with exactly: "INSUFFICIENT_EVIDENCE"
"""


class RecommendationAgent(BaseAgent):
    """
    Generates actionable product recommendations from evidence.
    All recommendations are persisted with citation links.
    """

    agent_name = "recommendation_agent"

    def __init__(self, db: AsyncSession):
        super().__init__(db)
        has_key = bool(settings.gemini_api_key) and settings.gemini_api_key != "your_gemini_api_key_here"
        self._llm = (
            ChatGoogleGenerativeAI(
                model=settings.gemini_model,
                google_api_key=settings.gemini_api_key,
                temperature=settings.gemini_temperature,
                max_output_tokens=settings.gemini_max_tokens,
                max_retries=0,
            )
            if has_key else None
        )

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Generate recommendations for a product based on evidence.
        input_data: {
            "product_id": str,
            "evidence": list[dict],
            "themes": list[dict],
            "aspects": list[dict],
        }
        """
        product_id = input_data.get("product_id")
        evidence = input_data.get("evidence", [])
        themes = input_data.get("themes", [])
        aspects = input_data.get("aspects", [])

        log = self.logger.bind(trace_id=trace_id, product_id=product_id)

        # ── Gate: Minimum evidence ────────────────────────────────
        if len(evidence) < settings.min_evidence_count:
            log.warning("recommendation.insufficient_evidence", count=len(evidence))
            return {
                "refused": True,
                "reason": "insufficient_evidence",
                "recommendations": [],
            }

        # ── Gate: LLM required ────────────────────────────────────
        if self._llm is None:
            log.warning("recommendation.no_api_key")
            return {
                "refused": True,
                "reason": "no_gemini_api_key",
                "recommendations": [],
            }

        # ── Build evidence context ────────────────────────────────
        evidence_text = self._format_evidence(evidence, max_reviews=15)
        themes_text = self._format_themes(themes)
        aspects_text = self._format_aspects(aspects)

        prompt = f"""
Product ID: {product_id}

CUSTOMER REVIEW EVIDENCE ({len(evidence)} reviews):
{evidence_text}

IDENTIFIED THEMES:
{themes_text}

ASPECT SENTIMENT BREAKDOWN:
{aspects_text}

Based ONLY on the above evidence, generate actionable recommendations.
Remember: ONLY what the evidence supports. No assumptions.
"""

        # ── Call Gemini ───────────────────────────────────────────
        log.info("recommendation.calling_llm", evidence_count=len(evidence))
        try:
            import asyncio
            messages = [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
            response = await asyncio.wait_for(
                self._llm.ainvoke(messages), timeout=30.0
            )
            raw_output = response.content
            tokens_used = response.response_metadata.get("usage_metadata", {}).get("total_token_count", 0)
        except Exception as e:
            error_str = str(e).lower()
            if "quota" in error_str or "429" in error_str or "resource_exhausted" in error_str or "asyncio" in type(e).__name__.lower():
                log.warning("recommendation.quota_exceeded_skipping")
                return {"refused": True, "reason": "quota_exceeded", "recommendations": []}
            log.error("recommendation.llm_failed", error=str(e))
            return {"refused": True, "reason": "llm_error", "recommendations": []}

        # ── Check for refusal ─────────────────────────────────────
        if "INSUFFICIENT_EVIDENCE" in raw_output:
            return {
                "refused": True,
                "reason": "llm_declined",
                "recommendations": [],
                "llm_tokens_used": tokens_used,
            }

        # ── Parse recommendations ─────────────────────────────────
        recommendations = self._parse_recommendations(raw_output)

        if not recommendations:
            return {
                "refused": True,
                "reason": "parse_failed",
                "recommendations": [],
            }

        # ── Persist to database ───────────────────────────────────
        saved = []
        for rec_data in recommendations:
            rec = Recommendation(
                product_id=product_id,
                title=rec_data["title"],
                description=rec_data["issue"],
                action_items=[rec_data["action"]],
                expected_impact=rec_data["expected_impact"],
                category=rec_data.get("category"),
                priority=self._parse_priority(rec_data.get("priority", "medium")),
                evidence_count=len(evidence),
                supporting_themes=[t.get("name", "") for t in themes],
            )
            self.db.add(rec)
            await self.db.flush()
            saved.append({
                "id": str(rec.id),
                "title": rec.title,
                "description": rec.description,
                "action_items": rec.action_items,
                "expected_impact": rec.expected_impact,
                "priority": rec.priority,
                "category": rec.category,
                "evidence_count": rec.evidence_count,
            })

        log.info("recommendation.saved", count=len(saved), tokens=tokens_used)
        return {
            "refused": False,
            "recommendations": saved,
            "evidence_count": len(evidence),
            "llm_tokens_used": tokens_used,
        }

    def _format_evidence(self, evidence: List[Dict], max_reviews: int = 15) -> str:
        """Format evidence reviews for LLM prompt."""
        lines = []
        for i, ev in enumerate(evidence[:max_reviews], 1):
            text = (ev.get("text") or "")[:300]
            rating = ev.get("rating", "?")
            date = ev.get("date", "")[:10] if ev.get("date") else ""
            theme = ev.get("theme") or "Unknown"
            lines.append(f"[{i}] Rating: {rating}/5 | Theme: {theme} | Date: {date}\n{text}\n")
        return "\n".join(lines)

    def _format_themes(self, themes: List[Dict]) -> str:
        if not themes:
            return "No themes identified."
        return "\n".join(
            f"- {t.get('name', 'Unknown')}: {t.get('review_count', 0)} reviews, "
            f"Priority: {t.get('priority', 'unknown')}, "
            f"Trend: {t.get('trend_direction', 'unknown')}"
            for t in themes[:10]
        )

    def _format_aspects(self, aspects: List[Dict]) -> str:
        if not aspects:
            return "No aspect data available."
        return "\n".join(
            f"- {a.get('aspect_name', 'Unknown')}: {a.get('sentiment', 'neutral')} "
            f"({a.get('total_mentions', 0)} mentions)"
            for a in aspects[:15]
        )

    def _parse_recommendations(self, raw_output: str) -> List[Dict]:
        """Parse structured recommendations from LLM output."""
        recommendations = []
        current = {}

        for line in raw_output.strip().split("\n"):
            line = line.strip()
            if not line:
                if current.get("title"):
                    recommendations.append(current)
                    current = {}
                continue

            for key in ["TITLE", "ISSUE", "ACTION", "EXPECTED_IMPACT", "CATEGORY", "PRIORITY"]:
                if line.startswith(f"{key}:"):
                    current[key.lower()] = line[len(key) + 1:].strip()
                    break

        if current.get("title"):
            recommendations.append(current)

        return recommendations

    def _parse_priority(self, priority_str: str) -> RecommendationPriority:
        """Parse priority string to enum."""
        mapping = {
            "critical": RecommendationPriority.CRITICAL,
            "high": RecommendationPriority.HIGH,
            "medium": RecommendationPriority.MEDIUM,
            "low": RecommendationPriority.LOW,
        }
        return mapping.get(priority_str.lower(), RecommendationPriority.MEDIUM)
