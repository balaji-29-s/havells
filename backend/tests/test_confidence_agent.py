"""
Unit tests for the Confidence Agent.
Tests: retrieval quality scoring, citation coverage, component weights.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock

from app.agents.confidence_agent import ConfidenceAgent


@pytest.fixture
def mock_db():
    db = AsyncMock()
    db.flush = AsyncMock()
    db.add = MagicMock()
    return db


@pytest.fixture
def agent(mock_db):
    return ConfidenceAgent(mock_db)


@pytest.fixture
def high_quality_evidence():
    return [
        {"review_id": f"r{i}", "text": "motor noise terrible", "relevance_score": 0.90 + i * 0.01}
        for i in range(10)
    ]


@pytest.fixture
def low_quality_evidence():
    return [
        {"review_id": f"r{i}", "text": "product review", "relevance_score": 0.1}
        for i in range(3)
    ]


class TestRetrievalQuality:
    def test_high_quality_evidence_scores_high(self, agent, high_quality_evidence):
        score = agent._compute_retrieval_quality(high_quality_evidence)
        assert score >= 0.85

    def test_low_quality_evidence_scores_low(self, agent, low_quality_evidence):
        score = agent._compute_retrieval_quality(low_quality_evidence)
        assert score < 0.4

    def test_empty_evidence_scores_zero(self, agent):
        score = agent._compute_retrieval_quality([])
        assert score == 0.0


class TestCitationCoverage:
    def test_sufficient_evidence_scores_high(self, agent, high_quality_evidence):
        score = agent._compute_citation_coverage(high_quality_evidence, answer_length=100)
        assert score >= 0.8

    def test_minimal_evidence_scores_low(self, agent):
        evidence = [{"review_id": "r1", "text": "review text", "relevance_score": 0.5}]
        score = agent._compute_citation_coverage(evidence, answer_length=500)
        assert score < 0.5


class TestConfidenceLabels:
    def test_high_confidence_label(self, agent):
        assert agent._confidence_to_label(0.85) == "high"

    def test_medium_confidence_label(self, agent):
        assert agent._confidence_to_label(0.65) == "medium"

    def test_low_confidence_label(self, agent):
        assert agent._confidence_to_label(0.40) == "low"

    def test_very_low_confidence_label(self, agent):
        assert agent._confidence_to_label(0.20) == "very_low"


class TestOverallConfidence:
    @pytest.mark.asyncio
    async def test_high_evidence_produces_high_confidence(self, agent, high_quality_evidence):
        result = await agent._execute(
            input_data={
                "evidence": high_quality_evidence,
                "themes": [{"confidence": 0.85}, {"confidence": 0.90}],
                "aspects": [{"confidence": 0.80}],
                "answer_length": 200,
            },
            trace_id="test"
        )
        assert result["confidence"] >= 0.5
        assert result["confidence_label"] in ("high", "medium")

    @pytest.mark.asyncio
    async def test_empty_evidence_produces_zero_confidence(self, agent):
        result = await agent._execute(
            input_data={
                "evidence": [],
                "themes": [],
                "aspects": [],
                "answer_length": 100,
            },
            trace_id="test"
        )
        assert result["confidence"] == 0.0
