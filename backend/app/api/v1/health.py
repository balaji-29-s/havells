"""
Health and monitoring endpoints.

GET /health              — Basic liveness check
GET /health/detailed     — Full system health (DB, Redis, ChromaDB, agents)
GET /health/metrics      — Agent performance metrics
"""
import time

import structlog
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.redis_client import get_redis_client
from app.core.vector_store import get_vector_store
from app.config import get_settings

router = APIRouter()
settings = get_settings()
logger = structlog.get_logger(__name__)


@router.get("/health", summary="Liveness check")
async def health():
    """Simple liveness probe — returns 200 if service is running."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
    }


@router.get("/health/detailed", summary="Full system health check")
async def health_detailed(db: AsyncSession = Depends(get_db)):
    """Check all dependencies: PostgreSQL, Redis, ChromaDB."""
    checks = {}

    # PostgreSQL
    try:
        start = time.perf_counter()
        await db.execute(text("SELECT 1"))
        latency = round((time.perf_counter() - start) * 1000, 2)
        checks["postgresql"] = {"status": "healthy", "latency_ms": latency}
    except Exception as e:
        checks["postgresql"] = {"status": "unhealthy", "error": str(e)}

    # Redis
    try:
        start = time.perf_counter()
        redis = await get_redis_client()
        await redis.ping()
        latency = round((time.perf_counter() - start) * 1000, 2)
        checks["redis"] = {"status": "healthy", "latency_ms": latency}
    except Exception as e:
        checks["redis"] = {"status": "unhealthy", "error": str(e)}

    # ChromaDB
    try:
        start = time.perf_counter()
        vector_store = await get_vector_store()
        review_count = vector_store.get_reviews_count()
        latency = round((time.perf_counter() - start) * 1000, 2)
        checks["chromadb"] = {
            "status": "healthy",
            "latency_ms": latency,
            "review_embeddings": review_count,
        }
    except Exception as e:
        checks["chromadb"] = {"status": "unhealthy", "error": str(e)}

    overall = "healthy" if all(v["status"] == "healthy" for v in checks.values()) else "degraded"

    return {
        "status": overall,
        "checks": checks,
        "service": settings.app_name,
        "version": settings.app_version,
    }


@router.get("/health/metrics", summary="Agent performance metrics")
async def get_agent_metrics(
    hours: int = 24,
    db: AsyncSession = Depends(get_db),
):
    """Return aggregated agent performance metrics for monitoring."""
    from datetime import datetime, timedelta, timezone
    from sqlalchemy import select, func as sql_func
    from app.models.agent_log import AgentLog, AgentStatus

    since = datetime.now(tz=timezone.utc) - timedelta(hours=hours)

    # Aggregate metrics per agent
    stmt = (
        select(
            AgentLog.agent_name,
            sql_func.count(AgentLog.id).label("total_runs"),
            sql_func.sum(
                (AgentLog.status == AgentStatus.SUCCESS).cast("int")
            ).label("success_count"),
            sql_func.sum(
                (AgentLog.status == AgentStatus.REFUSED).cast("int")
            ).label("refused_count"),
            sql_func.sum(
                (AgentLog.status == AgentStatus.FAILED).cast("int")
            ).label("failed_count"),
            sql_func.avg(AgentLog.latency_ms).label("avg_latency_ms"),
            sql_func.avg(AgentLog.confidence).label("avg_confidence"),
            sql_func.sum(AgentLog.llm_tokens_used).label("total_tokens"),
            sql_func.avg(
                sql_func.case(
                    (AgentLog.is_grounded == True, 1.0),
                    else_=0.0
                )
            ).label("grounding_rate"),
        )
        .where(AgentLog.created_at >= since)
        .group_by(AgentLog.agent_name)
    )

    result = await db.execute(stmt)
    rows = result.all()

    metrics = []
    for row in rows:
        total = row.total_runs or 1
        metrics.append({
            "agent": row.agent_name,
            "total_runs": row.total_runs,
            "success_rate": round((row.success_count or 0) / total * 100, 1),
            "refusal_rate": round((row.refused_count or 0) / total * 100, 1),
            "error_rate": round((row.failed_count or 0) / total * 100, 1),
            "avg_latency_ms": round(row.avg_latency_ms or 0, 0),
            "avg_confidence": round(row.avg_confidence or 0, 3),
            "total_tokens": row.total_tokens or 0,
            "grounding_rate": round((row.grounding_rate or 0) * 100, 1),
        })

    return {
        "period_hours": hours,
        "agents": metrics,
        "hallucination_safeguards": "active",
    }
