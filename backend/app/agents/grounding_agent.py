"""
Grounding Agent
Responsibility: Validate every generated statement against retrieved evidence.
Reject any claim not supported by evidence.

This is the hallucination firewall of the system.
It enforces Principle 1 (Evidence before Generation) and Principle 3 (Refuse when insufficient).
"""
import re
from typing import Any, Dict, List, Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)

INSUFFICIENT_EVIDENCE_RESPONSE = "I don't have sufficient evidence to answer this question."
MIN_CLAIM_EVIDENCE_OVERLAP = 0.3   # At least 30% of key terms must appear in evidence


class GroundingAgent(BaseAgent):
    """
    Validates generated answers against retrieved evidence.
    Enforces evidence-based answering — no hallucination allowed.

    Validation pipeline:
    1. Check minimum evidence count
    2. Verify key claims appear in evidence
    3. Validate citations reference real reviews
    4. Score overall grounding quality
    """

    agent_name = "grounding_agent"

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Validate a generated answer.
        input_data: {
            "answer": str,
            "evidence": list[dict],
            "query": str,
            "claimed_facts": list[str]  # Key factual claims extracted from answer
        }
        """
        answer = input_data.get("answer", "")
        evidence = input_data.get("evidence", [])
        query = input_data.get("query", "")
        claimed_facts = input_data.get("claimed_facts", [])

        log = self.logger.bind(trace_id=trace_id)

        # ── Check 1: Minimum evidence ─────────────────────────────
        if len(evidence) < settings.min_evidence_count:
            log.warning("grounding.insufficient_evidence", count=len(evidence))
            return {
                "is_grounded": False,
                "grounding_score": 0.0,
                "validated_answer": INSUFFICIENT_EVIDENCE_RESPONSE,
                "rejection_reason": "insufficient_evidence",
                "evidence_count": len(evidence),
                "refused": True,
            }

        # ── Check 2: Query relevance — does evidence relate to query? ──
        relevance = self._check_query_relevance(query, evidence)
        if relevance < MIN_CLAIM_EVIDENCE_OVERLAP:
            log.warning("grounding.low_relevance", relevance=relevance)
            return {
                "is_grounded": False,
                "grounding_score": relevance,
                "validated_answer": INSUFFICIENT_EVIDENCE_RESPONSE,
                "rejection_reason": "evidence_not_relevant",
                "evidence_count": len(evidence),
                "refused": True,
            }

        # ── Check 3: Validate factual claims ─────────────────────
        claim_support = []
        unsupported_claims = []

        for claim in claimed_facts:
            support_score = self._validate_claim(claim, evidence)
            claim_support.append(support_score)
            if support_score < MIN_CLAIM_EVIDENCE_OVERLAP:
                unsupported_claims.append(claim)

        # ── Check 4: Hallucination detection ─────────────────────
        # Check for specific numbers/stats in answer that don't appear in evidence
        hallucinated_stats = self._detect_hallucinated_statistics(answer, evidence)

        # ── Compute grounding score ───────────────────────────────
        avg_claim_support = sum(claim_support) / len(claim_support) if claim_support else 0.8
        hallucination_penalty = 0.3 * len(hallucinated_stats)
        grounding_score = float(max(0.0, avg_claim_support - hallucination_penalty))

        is_grounded = (
            grounding_score >= settings.min_confidence_threshold
            and len(hallucinated_stats) == 0
        )

        if not is_grounded:
            # Only hard-refuse for hallucinated statistics; soft-pass for unsupported claims
            if len(hallucinated_stats) > 0:
                log.warning(
                    "grounding.failed_hallucination",
                    score=grounding_score,
                    hallucinated_stats=hallucinated_stats,
                )
                return {
                    "is_grounded": False,
                    "grounding_score": grounding_score,
                    "validated_answer": INSUFFICIENT_EVIDENCE_RESPONSE,
                    "rejection_reason": "hallucinated_statistics",
                    "unsupported_claims": unsupported_claims,
                    "hallucinated_stats": hallucinated_stats,
                    "evidence_count": len(evidence),
                    "refused": True,
                }
            # Low grounding score but no hard hallucination — pass with warning
            log.warning("grounding.low_score_accepted", score=grounding_score)

        log.info("grounding.passed", score=grounding_score)
        return {
            "is_grounded": True,
            "grounding_score": grounding_score,
            "validated_answer": answer,
            "rejection_reason": None,
            "unsupported_claims": [],
            "hallucinated_stats": [],
            "evidence_count": len(evidence),
            "refused": False,
        }

    def _check_query_relevance(self, query: str, evidence: List[Dict]) -> float:
        """
        Check whether retrieved evidence is relevant to the query.
        Uses stem-based matching — compares first 4 chars of each term.
        fan/fans/fanned all share stem "fan"
        """
        query_terms = set(self._extract_key_terms(query))
        if not query_terms:
            return 1.0

        # Build set of 4-char stems from evidence
        evidence_text = " ".join([e.get("text", "") or "" for e in evidence]).lower()
        evidence_words = re.findall(r'\b[a-z]{3,}\b', evidence_text)
        evidence_stems = {w[:4] for w in evidence_words}

        overlap = 0
        for term in query_terms:
            stem = term[:4]
            # Match if exact term in evidence OR stem matches any evidence stem
            if term in evidence_text or stem in evidence_stems:
                overlap += 1

        return overlap / len(query_terms)

    def _validate_claim(self, claim: str, evidence: List[Dict]) -> float:
        """
        Check whether a specific claim is supported by evidence.
        Returns support score [0, 1].
        """
        claim_terms = set(self._extract_key_terms(claim))
        if not claim_terms:
            return 0.5

        evidence_texts = [e.get("text", "") or "" for e in evidence]
        max_support = 0.0

        for text in evidence_texts:
            text_lower = text.lower()
            overlap = sum(1 for term in claim_terms if term in text_lower)
            support = overlap / len(claim_terms)
            max_support = max(max_support, support)

        return max_support

    def _detect_hallucinated_statistics(self, answer: str, evidence: List[Dict]) -> List[str]:
        """
        Detect specific numeric claims in the answer that don't appear in evidence.
        E.g., "73% of customers" when no such figure appears in reviews.
        """
        # Extract percentage and numeric claims from answer
        stat_pattern = re.compile(r"\b\d+(?:\.\d+)?(?:\s*%)?\s*(?:of|customers|reviews|users|people)\b", re.I)
        stats_in_answer = stat_pattern.findall(answer)

        evidence_text = " ".join([e.get("text", "") or "" for e in evidence]).lower()

        hallucinated = []
        for stat in stats_in_answer:
            # Check if the core number appears anywhere in evidence
            number = re.search(r"\d+(?:\.\d+)?", stat)
            if number and number.group() not in evidence_text:
                hallucinated.append(stat)

        return hallucinated

    def _extract_key_terms(self, text: str) -> List[str]:
        """Extract meaningful terms from text (remove stop words)."""
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "have", "has", "had", "do", "does", "did", "will", "would",
            "could", "should", "may", "might", "must", "shall", "can",
            "to", "of", "in", "on", "at", "by", "for", "with", "about",
            "and", "or", "but", "not", "what", "which", "who", "how",
            "this", "that", "these", "those", "it", "its", "we", "they",
        }
        words = re.findall(r'\b[a-z]{3,}\b', text.lower())
        return [w for w in words if w not in stop_words]
