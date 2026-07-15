"""
Unit tests for the Grounding Agent — the hallucination firewall.
Tests: evidence gating, claim validation, hallucination detection.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock

from app.agents.grounding_agent import GroundingAgent, INSUFFICIENT_EVIDENCE_RESPONSE


@pytest.fixture
def mock_db():
    db = AsyncMock()
    db.flush = AsyncMock()
    db.add = MagicMock()
    return db


@pytest.fixture
def agent(mock_db):
    return GroundingAgent(mock_db)


@pytest.fixture
def good_evidence():
    return [
        {
            "review_id": "r1",
            "text": "The motor is making a terrible grinding noise. Very loud and annoying.",
            "rating": 2.0, "theme": "Noise & Vibration", "sentiment": "very_negative",
        },
        {
            "review_id": "r2",
            "text": "Motor noise is unbearable after 3 months. The fan vibrates a lot.",
            "rating": 1.0, "theme": "Noise & Vibration", "sentiment": "very_negative",
        },
        {
            "review_id": "r3",
            "text": "Noise from the motor is really disturbing sleep. Disappointed.",
            "rating": 2.0, "theme": "Noise & Vibration", "sentiment": "negative",
        },
    ]


class TestEvidenceGating:
    @pytest.mark.asyncio
    async def test_refuses_with_zero_evidence(self, agent):
        result = await agent._execute(
            input_data={
                "answer": "The motor is a major issue",
                "evidence": [],
                "query": "What are the motor issues?",
                "claimed_facts": [],
            },
            trace_id="test-trace"
        )
        assert result["refused"] is True
        assert result["is_grounded"] is False
        assert result["validated_answer"] == INSUFFICIENT_EVIDENCE_RESPONSE

    @pytest.mark.asyncio
    async def test_refuses_with_insufficient_evidence(self, agent):
        result = await agent._execute(
            input_data={
                "answer": "Motors are problematic",
                "evidence": [{"review_id": "r1", "text": "motor noise issue"}],  # Only 1, need 3
                "query": "motor issues",
                "claimed_facts": ["motor is problematic"],
            },
            trace_id="test-trace"
        )
        assert result["refused"] is True
        assert result["rejection_reason"] == "insufficient_evidence"


class TestClaimValidation:
    @pytest.mark.asyncio
    async def test_passes_supported_answer(self, agent, good_evidence):
        answer = "Motor noise is a significant issue affecting multiple customers."
        result = await agent._execute(
            input_data={
                "answer": answer,
                "evidence": good_evidence,
                "query": "What are the noise issues?",
                "claimed_facts": ["motor noise is a significant issue"],
            },
            trace_id="test-trace"
        )
        assert result["is_grounded"] is True
        assert result["refused"] is False
        assert result["validated_answer"] == answer

    @pytest.mark.asyncio
    async def test_rejects_irrelevant_evidence(self, agent):
        packaging_evidence = [
            {"review_id": f"r{i}", "text": "The box arrived damaged. Poor packaging quality."}
            for i in range(3)
        ]
        result = await agent._execute(
            input_data={
                "answer": "Motor overheating is a critical problem",
                "evidence": packaging_evidence,
                "query": "What are the motor issues?",
                "claimed_facts": ["motor overheating"],
            },
            trace_id="test-trace"
        )
        # Evidence about packaging doesn't support motor overheating claims
        assert result["is_grounded"] is False


class TestHallucinationDetection:
    def test_detects_fabricated_percentage(self, agent):
        answer = "73% of customers reported motor issues in the last quarter"
        evidence = [
            {"review_id": "r1", "text": "motor is noisy"},
            {"review_id": "r2", "text": "motor makes noise"},
            {"review_id": "r3", "text": "motor vibration problem"},
        ]
        hallucinated = agent._detect_hallucinated_statistics(answer, evidence)
        assert len(hallucinated) > 0

    def test_no_hallucination_for_general_statements(self, agent):
        answer = "Many customers have reported motor noise issues based on the reviews."
        evidence = [
            {"review_id": "r1", "text": "motor is very noisy"},
            {"review_id": "r2", "text": "noise from motor is terrible"},
            {"review_id": "r3", "text": "motor makes loud noise"},
        ]
        hallucinated = agent._detect_hallucinated_statistics(answer, evidence)
        assert len(hallucinated) == 0


class TestKeyTermExtraction:
    def test_extracts_meaningful_terms(self, agent):
        terms = agent._extract_key_terms("motor noise problem vibration")
        assert "motor" in terms
        assert "noise" in terms
        assert "problem" in terms

    def test_removes_stop_words(self, agent):
        terms = agent._extract_key_terms("the motor is making a lot of noise")
        assert "the" not in terms
        assert "is" not in terms
        assert "of" not in terms
        assert "motor" in terms
