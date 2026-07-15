"""
Redis client factory with connection pooling.
Used for: query cache, dashboard cache, conversation memory, rate limiting.
"""
import json
from typing import Any, Optional

import structlog
from redis.asyncio import Redis, from_url

from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)

_redis_client: Optional[Redis] = None


async def get_redis_client() -> Redis:
    """Return singleton Redis client with connection pool."""
    global _redis_client
    if _redis_client is None:
        _redis_client = await from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=True,
            max_connections=20,
        )
    return _redis_client


class CacheService:
    """High-level cache operations with JSON serialization and TTL management."""

    def __init__(self, redis: Redis):
        self._redis = redis

    async def get(self, key: str) -> Optional[Any]:
        """Get a cached value. Returns None on miss."""
        try:
            value = await self._redis.get(key)
            if value is None:
                return None
            return json.loads(value)
        except Exception as e:
            logger.warning("cache.get_failed", key=key, error=str(e))
            return None

    async def set(self, key: str, value: Any, ttl: int) -> bool:
        """Set a value with TTL (seconds). Returns True on success."""
        try:
            serialized = json.dumps(value, default=str)
            await self._redis.setex(key, ttl, serialized)
            return True
        except Exception as e:
            logger.warning("cache.set_failed", key=key, error=str(e))
            return False

    async def delete(self, key: str) -> bool:
        """Delete a cache key."""
        try:
            await self._redis.delete(key)
            return True
        except Exception as e:
            logger.warning("cache.delete_failed", key=key, error=str(e))
            return False

    async def delete_pattern(self, pattern: str) -> int:
        """Delete all keys matching a pattern. Returns count deleted."""
        try:
            keys = await self._redis.keys(pattern)
            if keys:
                return await self._redis.delete(*keys)
            return 0
        except Exception as e:
            logger.warning("cache.delete_pattern_failed", pattern=pattern, error=str(e))
            return 0

    async def get_or_set(self, key: str, fetch_fn, ttl: int) -> Any:
        """Cache-aside pattern: return cached value or compute and cache."""
        cached = await self.get(key)
        if cached is not None:
            logger.debug("cache.hit", key=key)
            return cached

        logger.debug("cache.miss", key=key)
        value = await fetch_fn()
        await self.set(key, value, ttl)
        return value

    async def store_conversation(self, session_id: str, messages: list, ttl: int = 7200) -> None:
        """Store conversation history for a session."""
        key = f"conversation:{session_id}"
        await self.set(key, messages, ttl)

    async def get_conversation(self, session_id: str) -> list:
        """Retrieve conversation history for a session."""
        key = f"conversation:{session_id}"
        return await self.get(key) or []
