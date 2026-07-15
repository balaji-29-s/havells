"""
Unit tests for the Trend Agent.
Tests: daily aggregation, moving averages, spike detection, trend direction.
"""
import pytest
from datetime import datetime, timedelta, date
from unittest.mock import AsyncMock, MagicMock

from app.agents.trend_agent import TrendAgent


@pytest.fixture
def mock_db():
    db = AsyncMock()
    db.flush = AsyncMock()
    db.add = MagicMock()
    return db


@pytest.fixture
def agent(mock_db):
    return TrendAgent(mock_db)


def make_review(days_ago: int, sentiment_score: float, rating: float):
    """Helper to create a mock review object."""
    r = MagicMock()
    r.review_date = datetime.utcnow() - timedelta(days=days_ago)
    r.overall_sentiment_score = sentiment_score
    r.rating = rating
    r.themes = []
    return r


class TestDailyAggregation:
    def test_aggregates_by_date(self, agent):
        reviews = [
            make_review(days_ago=0, sentiment_score=-0.5, rating=2.0),
            make_review(days_ago=0, sentiment_score=-0.8, rating=1.0),
            make_review(days_ago=1, sentiment_score=0.3, rating=4.0),
        ]
        daily = agent._aggregate_by_day(reviews)

        today = datetime.utcnow().date()
        yesterday = today - timedelta(days=1)

        assert daily[today]["count"] == 2
        assert daily[yesterday]["count"] == 1

    def test_counts_complaints_correctly(self, agent):
        reviews = [
            make_review(0, -0.5, 2.0),   # complaint
            make_review(0, -0.8, 1.0),   # complaint
            make_review(0, 0.6, 5.0),    # positive
            make_review(0, 0.0, 3.0),    # neutral
        ]
        daily = agent._aggregate_by_day(reviews)
        today = datetime.utcnow().date()
        assert daily[today]["complaint_count"] == 2
        assert daily[today]["positive_count"] == 1

    def test_empty_reviews_returns_empty(self, agent):
        daily = agent._aggregate_by_day([])
        assert len(daily) == 0

    def test_reviews_without_dates_skipped(self, agent):
        r = MagicMock()
        r.review_date = None
        r.overall_sentiment_score = -0.5
        r.rating = 2.0
        r.themes = []
        daily = agent._aggregate_by_day([r])
        assert len(daily) == 0


class TestMovingAverage:
    def test_7_day_window(self, agent):
        series = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
        ma = agent._moving_average(series, window=7)
        # First 6 entries should be None (window not filled)
        assert all(v is None for v in ma[:6])
        # 7th entry = mean(1..7) = 4.0
        assert abs(ma[6] - 4.0) < 0.01
        # Last entry = mean(4..10) = 7.0
        assert abs(ma[-1] - 7.0) < 0.01

    def test_window_larger_than_series(self, agent):
        series = [1.0, 2.0, 3.0]
        ma = agent._moving_average(series, window=30)
        assert all(v is None for v in ma)

    def test_single_element_series(self, agent):
        ma = agent._moving_average([5.0], window=7)
        assert ma == [None]


class TestSpikeDetection:
    def test_detects_obvious_spike(self, agent):
        # Baseline of 5, then sudden spike to 50
        series = [5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 50.0]
        ma = agent._moving_average(series, window=7)
        spikes = agent._detect_spikes(series, ma)
        # Last entry should be a spike
        assert spikes[-1] is True

    def test_no_spike_in_stable_series(self, agent):
        series = [5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0]
        ma = agent._moving_average(series, window=7)
        spikes = agent._detect_spikes(series, ma)
        # No spikes in a perfectly stable series
        assert not any(spikes[7:])  # Check non-None entries


class TestTrendDirection:
    def test_rising_trend(self, agent):
        series = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0]
        direction, velocity = agent._calculate_trend_direction(series)
        assert direction == "rising"
        assert velocity > 0

    def test_declining_trend(self, agent):
        series = [10.0, 9.0, 8.0, 7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0]
        direction, velocity = agent._calculate_trend_direction(series)
        assert direction == "declining"
        assert velocity < 0

    def test_stable_trend(self, agent):
        series = [5.0, 5.1, 4.9, 5.0, 5.1, 4.9, 5.0, 5.0, 5.1, 4.9]
        direction, velocity = agent._calculate_trend_direction(series)
        assert direction == "stable"

    def test_insufficient_data_returns_stable(self, agent):
        series = [3.0, 4.0]
        direction, velocity = agent._calculate_trend_direction(series)
        assert direction == "stable"
        assert velocity == 0.0
