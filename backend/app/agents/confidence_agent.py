"""
Confidence Agent
Responsibility: Estimate answer confidence using:
  - Retrieval quality (relevance scores)
  - Theme confidence (from BERTopic)
  - Aspect confidence (from sentiment model)
  - Citation coverage (how much evidence supports the answer)
"""
from typing import Any, Dict, List, Optional

import numpy as np
import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.base import BaseAgent
from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)

# Confidence component weights
WEIGHT_RETRIEVAL = 0.35
WEIGHT_CITATION_COVERAGE = 0.30
WEIGHT_THEME_CONF = 0.20
WEIGHT_ASPECT_CONF = 0.15


class ConfidenceAgent(BaseAgent):
    """
    Computes a calibrated confidence score for generated answers.
    Higher confidence = answer is better supported by evidence.
    """

    agent_name = "confidence_agent"

    async def _execute(self, input_data: Any, trace_id: str) -> dict:
        """
        Compute confidence for an answer.
        input_data: {
            "evidence": list[dict],
            "themes": list[dict],      # Theme objects with confidence field
            "aspects": list[dict],     # Aspect objects with confidence field
            "answer_length": int,
        }
        """
        evidence = input_data.get("evidence", [])
        themes = input_data.get("themes", [])
        aspects = input_data.get("aspects", [])
        answer_length = input_data.get("answer_length", 100)

        log = self.logger.bind(trace_id=trace_id)

        # ── Component 1: Retrieval quality ─────────────────────────
        retrieval_score = self._compute_retrieval_quality(evidence)

        # ── Component 2: Citation coverage ────────────────────────
        citation_score = self._compute_citation_coverage(evidence, answer_length)

        # ── Component 3: Theme confidence ─────────────────────────
        theme_score = self._compute_theme_confidence(themes)

        # ── Component 4: Aspect confidence ────────────────────────
        aspect_score = self._compute_aspect_confidence(aspects)

        # ── Weighted combination ──────────────────────────────────
        confidence = (
            WEIGHT_RETRIEVAL * retrieval_score
            + WEIGHT_CITATION_COVERAGE * citation_score
            + WEIGHT_THEME_CONF * theme_score
            + WEIGHT_ASPECT_CONF * aspect_score
        )

        confidence = float(np.clip(confidence, 0.0, 1.0))
        label = self._confidence_to_label(confidence)

        log.info(
            "confidence.computed",
            overall=confidence,
            retrieval=retrieval_score,
            citation=citation_score,
            theme=theme_score,
            aspect=aspect_score,
        )

        return {
            "confidence": confidence,
            "confidence_label": label,
            "components": {
                "retrieval_quality": round(retrieval_score, 3),
                "citation_coverage": round(citation_score, 3),
                "theme_confidence": round(theme_score, 3),
                "aspect_confidence": round(aspect_score, 3),
            },
        }

    def _compute_retrieval_quality(self, evidence: List[Dict]) -> float:
        """Quality of retrieved evidence based on relevance scores."""
        if not evidence:
            return 0.0

        scores = [e.get("relevance_score", 0) for e in evidence if e.get("relevance_score") is not None]
        if not scores:
            return 0.3

        # Average of top-5 scores
        top_scores = sorted(scores, reverse=True)[:5]
        return float(np.mean(top_scores))

    def _compute_citation_coverage(self, evidence: List[Dict], answer_length: int) -> float:
        """
        How well the evidence covers the answer's claims.
        Uses evidence count relative to answer complexity.
        """
        if not evidence:
            return 0.0

        evidence_count = len(evidence)

        # Heuristic: longer answers need more evidence
        # 1-3 reviews for short answers, 5+ for long answers
        required = max(settings.min_evidence_count, answer_length // 100)
        coverage = min(evidence_count / required, 1.0)
        return float(coverage)

    def _compute_theme_confidence(self, themes: List[Dict]) -> float:
        """Average confidence of themes used in the answer."""
        if not themes:
            return 0.5  # Neutral when no theme data

        confidences = [t.get("confidence", 0.5) for t in themes]
        return float(np.mean(confidences))

    def _compute_aspect_confidence(self, aspects: List[Dict]) -> float:
        """Average confidence of aspects used in the answer."""
        if not aspects:
            return 0.5  # Neutral when no aspect data

        confidences = [a.get("confidence", 0.5) for a in aspects]
        return float(np.mean(confidences))

    def _confidence_to_label(self, confidence: float) -> str:
        """Map numeric confidence to human-readable label."""
        if confidence >= 0.8:
            return "high"
        elif confidence >= 0.5:
            return "medium"
        elif confidence >= 0.3:
            return "low"
        return "very_low"
