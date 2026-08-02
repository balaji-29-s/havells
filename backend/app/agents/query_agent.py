"""
Query Agent (Question Planner + Reasoning)
Responsibility: Classify query → Plan retrieval → Retrieve evidence → 
                Ground → Reason → Compute confidence → Return grounded answer.

This is the main Q&A orchestration agent.
Every answer must be grounded in retrieved evidence.
"""
from typing import Any, Dict, List, Optional

import structlog
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.schema import HumanMessage, SystemMessage
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.agents.retrieval_agent import RetrievalAgent
from app.agents.grounding_agent import GroundingAgent, INSUFFICIENT_EVIDENCE_RESPONSE
from app.agents.confidence_agent import ConfidenceAgent
from app.config import get_settings
from app.schemas.query import QueryFilters, QueryType

settings = get_settings()
logger = structlog.get_logger(__name__)

# Query classification examples for few-shot prompting
QUERY_CLASSIFIER_PROMPT = """Classify this product intelligence query into exactly one category.

Categories:
- trend_query: About changes over time, rising/declining issues
- comparison_query: Comparing products, models, or time periods
- product_query: About a specific product's performance/issues
- theme_query: About a specific issue or topic (noise, motor, etc.)
- recommendation_query: Asking for action recommendations
- summary_query: Asking for an overview or executive summary
- evidence_query: Asking to see specific reviews or evidence

Query: {query}

Respond with ONLY the category name, nothing else."""

REASONING_SYSTEM_PROMPT = """You are a Product Intelligence Analyst for Havells India.

Your role is to answer product manager questions using ONLY the provided customer review evidence.

STRICT RULES:
1. Every claim must be based on the provided evidence reviews.
2. Cite specific evidence by saying "Review [N] states..." or "Based on [N] reviews..."
3. If evidence is insufficient, say ONLY: "I don't have sufficient evidence to answer this question."
4. Be specific about products, aspects, and timeframes.
5. Structure your answer:
   - Direct answer to the question
   - Key evidence points
   - Confidence level
   - Recommended action (if applicable)
6. NEVER invent statistics, percentages, or trends not visible in the evidence.
"""


def _has_gemini_key() -> bool:
    """Return True if a real Gemini API key is configured."""
    key = settings.gemini_api_key
    return bool(key) and key != "your_gemini_api_key_here"


class QueryAgent(BaseAgent):
    """
    Main Q&A orchestration agent.
    Pipeline: Classify → Retrieve → Validate → Reason → Ground → Confidence → Return
    """

    agent_name = "query_agent"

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
            if _has_gemini_key()
            else None
        )
        self._retrieval_agent = RetrievalAgent(db)
        self._grounding_agent = GroundingAgent(db)
        self._confidence_agent = ConfidenceAgent(db)

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Process a product intelligence query end-to-end.
        input_data: {
            "query": str,
            "filters": QueryFilters,
            "session_id": str,
            "conversation_history": list
        }
        """
        query = input_data.get("query", "")
        filters = input_data.get("filters", QueryFilters())
        session_id = input_data.get("session_id")
        history = input_data.get("conversation_history", [])

        log = self.logger.bind(trace_id=trace_id, session_id=session_id)
        log.info("query_agent.start", query=query[:80])

        # ── Step 1: Classify query ────────────────────────────────
        query_type = await self._classify_query(query)
        log.info("query_agent.classified", query_type=query_type)

        # ── Step 2: Retrieve evidence (REQUIRED before generation) ─
        retrieval_result = await self._retrieval_agent.run(
            input_data={
                "query": query,
                "filters": filters,
                "top_k": settings.retrieval_top_k,
            },
            trace_id=trace_id,
        )

        evidence = retrieval_result.get("evidence", [])
        evidence_count = len(evidence)

        # ── Step 3: Gate — refuse if insufficient evidence ────────
        if not retrieval_result.get("sufficient", False):
            log.warning("query_agent.insufficient_evidence", count=evidence_count)
            return {
                "answer": INSUFFICIENT_EVIDENCE_RESPONSE,
                "confidence": 0.0,
                "confidence_label": "very_low",
                "evidence": [],
                "evidence_count": evidence_count,
                "query_type": query_type,
                "refused": True,
                "refusal_reason": "insufficient_evidence",
                "is_grounded": False,
                "grounding_score": 0.0,
            }

        # ── Step 3b: Gate — refuse if no LLM configured ──────────
        if self._llm is None:
            # Return evidence-only answer without LLM reasoning
            evidence_summary = self._format_evidence_for_prompt(evidence, max_items=5)
            no_llm_answer = (
                "AI reasoning is not available (no Gemini API key configured). "
                f"Here are the top {min(evidence_count, 5)} relevant reviews found:\n\n"
                + evidence_summary
            )
            confidence_result = await self._confidence_agent.run(
                input_data={"evidence": evidence, "themes": [], "aspects": [], "answer_length": len(no_llm_answer)},
                trace_id=trace_id,
            )
            return {
                "answer": no_llm_answer,
                "confidence": confidence_result.get("confidence", 0.3),
                "confidence_label": "low",
                "confidence_components": confidence_result.get("components", {}),
                "evidence": evidence[:10],
                "evidence_count": evidence_count,
                "query_type": query_type,
                "refused": False,
                "is_grounded": True,
                "grounding_score": 0.5,
                "llm_tokens_used": 0,
            }

        # ── Step 4: Build LLM prompt with evidence context ────────
        evidence_context = self._format_evidence_for_prompt(evidence)
        full_prompt = self._build_prompt(query, evidence_context, query_type, history)

        # ── Step 5: Generate answer ───────────────────────────────
        log.info("query_agent.generating", evidence_count=evidence_count)
        try:
            import asyncio as _asyncio
            messages = [
                SystemMessage(content=REASONING_SYSTEM_PROMPT),
                HumanMessage(content=full_prompt),
            ]
            response = await _asyncio.wait_for(
                self._llm.ainvoke(messages), timeout=30.0
            )
            raw_answer = response.content
            tokens_used = response.response_metadata.get("usage_metadata", {}).get("total_token_count", 0)
        except Exception as e:
            error_str = str(e).lower()
            if "quota" in error_str or "429" in error_str or "resource_exhausted" in error_str or "timeout" in error_str or "timed out" in error_str:
                log.warning("query_agent.quota_exceeded")
                evidence_summary = self._format_evidence_for_prompt(evidence, max_items=5)
                return {
                    "answer": f"Gemini API quota exceeded. Here are the top relevant reviews found:\n\n{evidence_summary}",
                    "confidence": 0.3, "confidence_label": "low",
                    "confidence_components": {},
                    "evidence": evidence[:10], "evidence_count": evidence_count,
                    "query_type": query_type, "refused": False,
                    "is_grounded": True, "grounding_score": 0.5, "llm_tokens_used": 0,
                }
            log.error("query_agent.llm_failed", error=str(e))
            raise

        # ── Step 6: Ground the answer ─────────────────────────────
        claimed_facts = self._extract_claims(raw_answer)
        grounding_result = await self._grounding_agent.run(
            input_data={
                "answer": raw_answer,
                "evidence": evidence,
                "query": query,
                "claimed_facts": claimed_facts,
            },
            trace_id=trace_id,
        )

        final_answer = grounding_result.get("validated_answer", INSUFFICIENT_EVIDENCE_RESPONSE)
        is_grounded = grounding_result.get("is_grounded", False)

        if grounding_result.get("refused"):
            return {
                "answer": final_answer,
                "confidence": 0.0,
                "confidence_label": "very_low",
                "evidence": evidence[:5],
                "evidence_count": evidence_count,
                "query_type": query_type,
                "refused": True,
                "refusal_reason": grounding_result.get("rejection_reason"),
                "is_grounded": False,
                "llm_tokens_used": tokens_used,
            }

        # ── Step 7: Compute confidence ────────────────────────────
        confidence_result = await self._confidence_agent.run(
            input_data={
                "evidence": evidence,
                "themes": [],
                "aspects": [],
                "answer_length": len(final_answer),
            },
            trace_id=trace_id,
        )

        confidence = confidence_result.get("confidence", 0.5)
        confidence_label = confidence_result.get("confidence_label", "medium")

        log.info(
            "query_agent.complete",
            query_type=query_type,
            evidence_count=evidence_count,
            confidence=confidence,
            tokens=tokens_used,
        )

        return {
            "answer": final_answer,
            "confidence": confidence,
            "confidence_label": confidence_label,
            "confidence_components": confidence_result.get("components", {}),
            "evidence": evidence[:10],     # Return top 10 supporting reviews
            "evidence_count": evidence_count,
            "query_type": query_type,
            "refused": False,
            "is_grounded": is_grounded,
            "grounding_score": grounding_result.get("grounding_score", 0.0),
            "llm_tokens_used": tokens_used,
        }

    async def _classify_query(self, query: str) -> str:
        """Classify query type using Gemini, or keyword fallback."""
        if self._llm is None:
            return QueryType.PRODUCT_QUERY
        try:
            prompt = QUERY_CLASSIFIER_PROMPT.format(query=query)
            response = await self._llm.ainvoke([HumanMessage(content=prompt)])
            query_type = response.content.strip().lower()
            valid_types = {qt.value for qt in QueryType}
            return query_type if query_type in valid_types else QueryType.PRODUCT_QUERY
        except Exception:
            return QueryType.PRODUCT_QUERY

    def _format_evidence_for_prompt(self, evidence: List[Dict], max_items: int = 15) -> str:
        """Format evidence reviews for inclusion in LLM prompt."""
        lines = []
        for i, ev in enumerate(evidence[:max_items], 1):
            text = (ev.get("text") or "")[:400]
            rating = ev.get("rating", "?")
            date = (ev.get("date") or "")[:10]
            theme = ev.get("theme") or "General"
            sentiment = ev.get("sentiment") or "neutral"
            score = f"{ev.get('relevance_score', 0):.2f}"
            lines.append(
                f"[Review {i}] Rating: {rating}/5 | Theme: {theme} | "
                f"Sentiment: {sentiment} | Date: {date} | Relevance: {score}\n{text}\n"
            )
        return "\n---\n".join(lines)

    def _build_prompt(
        self,
        query: str,
        evidence_context: str,
        query_type: str,
        history: List[Dict],
    ) -> str:
        """Build the full reasoning prompt."""
        history_text = ""
        if history:
            history_text = "\n\nPREVIOUS CONVERSATION:\n" + "\n".join(
                f"Q: {h['query']}\nA: {h['answer'][:200]}" for h in history[-3:]
            )

        return f"""QUERY TYPE: {query_type}

QUESTION: {query}
{history_text}

SUPPORTING EVIDENCE FROM CUSTOMER REVIEWS:
{evidence_context}

Based ONLY on the above evidence, answer the question.
Include citation numbers like [Review 1], [Review 2] when referencing specific reviews.
"""

    def _extract_claims(self, answer: str) -> List[str]:
        """Extract key factual claims from the answer for grounding validation."""
        # Split into sentences, return substantive ones
        import re
        sentences = re.split(r'[.!?]+', answer)
        return [s.strip() for s in sentences if len(s.strip()) > 20][:10]
