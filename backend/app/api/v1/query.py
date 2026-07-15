"""
Query API — Evidence-grounded Q&A for product managers.

Endpoints:
  POST /query     — Ask a product intelligence question
"""
import uuid

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.redis_client import get_redis_client, CacheService
from app.agents.query_agent import QueryAgent
from app.config import get_settings
from app.schemas.query import QueryRequest, QueryResponse

router = APIRouter()
settings = get_settings()
logger = structlog.get_logger(__name__)


@router.post(
    "/query",
    response_model=QueryResponse,
    summary="Ask a product intelligence question",
    description="""
Ask any question about product performance, issues, trends, or recommendations.

Every answer is:
- Grounded in real customer review evidence
- Accompanied by supporting citations
- Assigned a confidence score
- Refused if evidence is insufficient

Examples:
- "What are the top 3 issues with the Havells Fan model X?"
- "How has noise complaint volume changed in the last 30 days?"
- "Which product has the worst motor issues?"
- "What should we fix first to improve customer ratings?"
    """,
)
async def query(
    request: QueryRequest,
    db: AsyncSession = Depends(get_db),
) -> QueryResponse:
    """
    Execute a grounded product intelligence query.
    Returns evidence-backed answer with confidence score.
    """
    trace_id = str(uuid.uuid4())
    logger.info(
        "api.query.received",
        query=request.query[:80],
        session_id=request.session_id,
        trace_id=trace_id,
    )

    redis = await get_redis_client()
    cache = CacheService(redis)

    # Check cache for identical queries (skip if session-specific)
    if not request.session_id:
        cache_key = f"query:{hash(request.query + str(request.filters.model_dump()))}"
        cached = await cache.get(cache_key)
        if cached:
            logger.info("api.query.cache_hit", trace_id=trace_id)
            return QueryResponse(**cached)

    # Load conversation history
    conversation_history = []
    if request.session_id:
        conversation_history = await cache.get_conversation(request.session_id)

    # Run query agent
    agent = QueryAgent(db)
    try:
        result = await agent.run(
            input_data={
                "query": request.query,
                "filters": request.filters,
                "session_id": request.session_id,
                "conversation_history": conversation_history,
            },
            trace_id=trace_id,
        )
    except Exception as e:
        logger.error("api.query.failed", error=str(e), trace_id=trace_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Query processing failed. Please try again.",
        )

    result["trace_id"] = trace_id

    # Update conversation history
    if request.session_id:
        conversation_history.append({
            "query": request.query,
            "answer": result.get("answer", ""),
        })
        await cache.store_conversation(request.session_id, conversation_history[-10:])

    # Cache non-session results
    if not request.session_id and result.get("is_grounded"):
        await cache.set(cache_key, result, settings.redis_query_ttl)

    return QueryResponse(**result)
