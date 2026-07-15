"""
ChromaDB vector store client.
Manages two collections: review_embeddings and theme_embeddings.
Handles auth, collection initialization, and query operations.
"""
from typing import Dict, List, Optional, Any

import structlog
import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import get_settings

settings = get_settings()
logger = structlog.get_logger(__name__)

_vector_store: Optional["VectorStore"] = None


async def get_vector_store() -> "VectorStore":
    """Return singleton VectorStore instance."""
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStore()
        await _vector_store.ensure_collections()
    return _vector_store


class VectorStore:
    """
    Wraps ChromaDB client with typed operations for reviews and themes.
    All embeddings are pre-computed and passed in — this class only stores/retrieves.
    """

    def __init__(self):
        self._client = chromadb.HttpClient(
            host=settings.chroma_host,
            port=settings.chroma_port,
            settings=ChromaSettings(
                chroma_client_auth_provider="chromadb.auth.token.TokenAuthClientProvider",
                chroma_client_auth_credentials=settings.chroma_auth_token,
            ),
        )
        self._reviews_collection = None
        self._themes_collection = None

    async def ensure_collections(self) -> None:
        """Create collections if they don't exist (idempotent)."""
        self._reviews_collection = self._client.get_or_create_collection(
            name=settings.chroma_reviews_collection,
            metadata={
                "hnsw:space": "cosine",
                "description": "Review text embeddings with metadata",
            },
        )
        self._themes_collection = self._client.get_or_create_collection(
            name=settings.chroma_themes_collection,
            metadata={
                "hnsw:space": "cosine",
                "description": "Theme embeddings for semantic theme matching",
            },
        )
        logger.info(
            "vector_store.collections_ready",
            reviews_count=self._reviews_collection.count(),
            themes_count=self._themes_collection.count(),
        )

    def upsert_reviews(
        self,
        ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[Dict[str, Any]],
    ) -> None:
        """Upsert review embeddings. Uses upsert to handle re-processing."""
        if not ids:
            return
        self._reviews_collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
        logger.info("vector_store.reviews_upserted", count=len(ids))

    def upsert_themes(
        self,
        ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[Dict[str, Any]],
    ) -> None:
        """Upsert theme embeddings."""
        if not ids:
            return
        self._themes_collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    def query_reviews(
        self,
        query_embedding: List[float],
        n_results: int = 20,
        where: Optional[Dict] = None,
        where_document: Optional[Dict] = None,
    ) -> Dict:
        """
        Vector similarity search on reviews.
        Returns chroma result dict with ids, documents, distances, metadatas.
        """
        kwargs = {
            "query_embeddings": [query_embedding],
            "n_results": min(n_results, self._reviews_collection.count() or 1),
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where
        if where_document:
            kwargs["where_document"] = where_document

        return self._reviews_collection.query(**kwargs)

    def query_themes(
        self,
        query_embedding: List[float],
        n_results: int = 10,
    ) -> Dict:
        """Vector similarity search on themes."""
        count = self._themes_collection.count()
        if count == 0:
            return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}
        return self._themes_collection.query(
            query_embeddings=[query_embedding],
            n_results=min(n_results, count),
            include=["documents", "metadatas", "distances"],
        )

    def get_reviews_count(self) -> int:
        return self._reviews_collection.count() if self._reviews_collection else 0

    def get_themes_count(self) -> int:
        return self._themes_collection.count() if self._themes_collection else 0
