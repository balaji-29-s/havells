"""
Application configuration — loaded from environment variables.
All settings are validated at startup via Pydantic.
"""
from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Application ─────────────────────────────────────────────
    app_name: str = "Havells Insight OS"
    app_version: str = "1.0.0"
    environment: str = Field(default="production", pattern="^(development|staging|production)$")
    log_level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    debug: bool = False

    # ── CORS ────────────────────────────────────────────────────
    cors_origins: str = "http://localhost:3000"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",")]

    # ── PostgreSQL ───────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql+asyncpg://havells:havells_secret@localhost:5432/havells_insight"
    )
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: int = 30

    # ── Redis ────────────────────────────────────────────────────
    redis_url: str = Field(default="redis://:redis_secret@localhost:6379/0")
    redis_cache_ttl: int = 3600          # 1 hour default
    redis_dashboard_ttl: int = 300       # 5 minutes for dashboard
    redis_query_ttl: int = 1800          # 30 minutes for query results

    # ── ChromaDB ─────────────────────────────────────────────────
    chroma_host: str = "localhost"
    chroma_port: int = 8000   # 8000 inside Docker, 8001 on host
    chroma_auth_token: str = "chroma_secret"
    chroma_reviews_collection: str = "review_embeddings"
    chroma_themes_collection: str = "theme_embeddings"

    # ── Google Gemini ─────────────────────────────────────────────
    gemini_api_key: str = Field(default="")
    gemini_model: str = "gemini-2.5-flash"
    gemini_temperature: float = 0.1       # Low temp = more deterministic
    gemini_max_tokens: int = 8192

    # ── Sentence Transformers ─────────────────────────────────────
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_batch_size: int = 64

    # ── Retrieval ─────────────────────────────────────────────────
    retrieval_top_k: int = 20
    retrieval_vector_weight: float = 0.6
    retrieval_bm25_weight: float = 0.4
    min_evidence_count: int = 3           # Minimum reviews to answer
    min_confidence_threshold: float = 0.3

    # ── BERTopic ──────────────────────────────────────────────────
    topic_min_cluster_size: int = 5
    topic_n_gram_range: tuple = (1, 2)

    # ── Spam Detection ────────────────────────────────────────────
    spam_min_length: int = 10
    spam_max_duplicate_ratio: float = 0.8

    # ── Trend Analysis ────────────────────────────────────────────
    trend_window_days: int = 30
    spike_std_multiplier: float = 2.0

    # ── Rate Limiting ─────────────────────────────────────────────
    rate_limit_requests: int = 100
    rate_limit_window: int = 60


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings instance — loaded once at startup."""
    return Settings()
