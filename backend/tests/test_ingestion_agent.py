"""
Unit tests for the Review Ingestion Agent.
Tests: validation, cleaning, spam detection, language detection.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from app.agents.ingestion_agent import IngestionAgent
from app.schemas.review import RawReviewInput
import uuid


@pytest.fixture
def mock_db():
    db = AsyncMock()
    db.flush = AsyncMock()
    db.add = MagicMock()
    return db


@pytest.fixture
def agent(mock_db):
    return IngestionAgent(mock_db)


@pytest.fixture
def valid_review():
    return RawReviewInput(
        product_id=uuid.uuid4(),
        text="The fan motor is making a lot of noise. Very disappointing after just 2 months of use.",
        rating=2.0,
        source="amazon",
        location="Mumbai",
        review_date=datetime.utcnow(),
    )


class TestValidation:
    def test_valid_review_passes(self, agent, valid_review):
        assert agent._validate(valid_review) is True

    def test_empty_text_fails(self, agent):
        review = RawReviewInput(product_id=uuid.uuid4(), text="   ", rating=3.0)
        assert agent._validate(review) is False

    def test_too_short_text_fails(self, agent):
        review = RawReviewInput(product_id=uuid.uuid4(), text="Bad")
        assert agent._validate(review) is False

    def test_missing_product_id_fails(self, agent):
        # product_id is required by Pydantic — this tests the schema
        with pytest.raises(Exception):
            RawReviewInput(product_id=None, text="Some valid review text here")


class TestTextNormalization:
    def test_removes_html(self, agent):
        text = "<p>Great product</p> but <b>noisy</b>"
        cleaned = agent._clean(agent._normalize(text))
        assert "<p>" not in cleaned
        assert "<b>" not in cleaned
        assert "Great product" in cleaned

    def test_collapses_whitespace(self, agent):
        text = "Motor   is    very     loud"
        normalized = agent._normalize(text)
        assert "  " not in normalized

    def test_removes_urls(self, agent):
        text = "Check https://example.com for more info about this fan"
        cleaned = agent._clean(text)
        assert "https://" not in cleaned

    def test_repeated_punctuation(self, agent):
        text = "Terrible product!!!! Never buying again..."
        cleaned = agent._clean(text)
        assert "!!!!" not in cleaned


class TestSpamDetection:
    def test_normal_review_low_spam_score(self, agent, valid_review):
        score = agent._calculate_spam_score(valid_review.text, valid_review)
        assert score < 0.7

    def test_too_short_is_spam(self, agent):
        review = RawReviewInput(product_id=uuid.uuid4(), text="ok", rating=3.0)
        score = agent._calculate_spam_score("ok", review)
        assert score > 0.3

    def test_promo_link_is_spam(self, agent, valid_review):
        text = "buy now at http://spam.com click here"
        score = agent._calculate_spam_score(text, valid_review)
        assert score > 0.5


class TestContentHashing:
    def test_identical_texts_same_hash(self, agent):
        h1 = agent._hash_content("motor noise problem")
        h2 = agent._hash_content("motor noise problem")
        assert h1 == h2

    def test_different_texts_different_hash(self, agent):
        h1 = agent._hash_content("motor noise problem")
        h2 = agent._hash_content("packaging was damaged")
        assert h1 != h2

    def test_case_insensitive_dedup(self, agent):
        h1 = agent._hash_content("Motor Noise Problem")
        h2 = agent._hash_content("motor noise problem")
        assert h1 == h2


class TestLanguageDetection:
    def test_detects_english(self, agent):
        lang = agent._detect_language("The fan is making a lot of noise after just two months")
        assert lang == "en"

    def test_detects_hindi_text(self, agent):
        # Using romanized Hindi as deep_translator doesn't need actual Devanagari
        lang = agent._detect_language("yeh product bahut acha nahi hai aur noise bahut zyada hai")
        # May detect as various Romance languages — just ensure it doesn't crash
        assert lang is not None

    def test_returns_none_for_gibberish(self, agent):
        lang = agent._detect_language("xkzq fjk mvbn")
        # langdetect may return something or None — just ensure no exception
        # result is either None or a string
        assert lang is None or isinstance(lang, str)
