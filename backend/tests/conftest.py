"""
Shared pytest fixtures for all tests.
Uses in-memory SQLite for fast, isolated unit tests.
"""
import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, MagicMock


@pytest.fixture(scope="session")
def event_loop_policy():
    """Use default asyncio policy."""
    import asyncio
    return asyncio.DefaultEventLoopPolicy()


@pytest.fixture
def mock_db():
    """Standard mock async database session."""
    db = AsyncMock()
    db.flush = AsyncMock(return_value=None)
    db.commit = AsyncMock(return_value=None)
    db.rollback = AsyncMock(return_value=None)
    db.close = AsyncMock(return_value=None)
    db.add = MagicMock()
    db.execute = AsyncMock()
    return db


@pytest.fixture
def mock_redis():
    """Mock Redis client."""
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    redis.set = AsyncMock(return_value=True)
    redis.setex = AsyncMock(return_value=True)
    redis.delete = AsyncMock(return_value=1)
    redis.ping = AsyncMock(return_value=True)
    return redis


@pytest.fixture
def mock_vector_store():
    """Mock ChromaDB vector store."""
    store = MagicMock()
    store.query_reviews = MagicMock(return_value={
        "ids": [[]],
        "documents": [[]],
        "metadatas": [[]],
        "distances": [[]],
    })
    store.upsert_reviews = MagicMock()
    store.get_reviews_count = MagicMock(return_value=0)
    return store
