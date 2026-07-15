"""
Havells Insight OS — FastAPI Application Entry Point

Registers all routers, middleware, startup/shutdown lifecycle,
OpenAPI documentation, and global exception handlers.
"""
import time
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, make_asgi_app

from app.config import get_settings
from app.core.database import engine, Base
from app.core.logging import configure_logging
from app.core.redis_client import get_redis_client
from app.core.vector_store import get_vector_store
from app.api.v1 import reviews, query, dashboard, trends, themes, evidence, health, executive, products

settings = get_settings()
configure_logging(settings.log_level)
logger = structlog.get_logger(__name__)

# ─── Prometheus Metrics ──────────────────────────────────────────
REQUEST_COUNT = Counter(
    "havells_http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"],
)
REQUEST_LATENCY = Histogram(
    "havells_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "endpoint"],
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle — startup and shutdown."""
    logger.info("startup.begin", app=settings.app_name, version=settings.app_version)

    # Initialize database tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("startup.database_ready")

    # Warm up Redis connection
    redis = await get_redis_client()
    await redis.ping()
    logger.info("startup.redis_ready")

    # Warm up ChromaDB collections
    vector_store = await get_vector_store()
    await vector_store.ensure_collections()
    logger.info("startup.vector_store_ready")

    logger.info("startup.complete")
    yield

    # Graceful shutdown
    logger.info("shutdown.begin")
    await engine.dispose()
    logger.info("shutdown.complete")


# ─── Application Factory ─────────────────────────────────────────
def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="""
## Havells Insight OS

Enterprise Multi-Agent Customer Intelligence Platform.

Transforms raw customer reviews into trustworthy, evidence-grounded business intelligence.

### Key Principles
- Every answer is grounded in retrieved evidence
- Every claim references supporting reviews
- Refuses to answer when evidence is insufficient
        """,
        openapi_url="/api/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # ── Middleware ────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    # ── Request Instrumentation ───────────────────────────────────
    @app.middleware("http")
    async def instrument_requests(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start
        endpoint = request.url.path
        REQUEST_COUNT.labels(request.method, endpoint, response.status_code).inc()
        REQUEST_LATENCY.labels(request.method, endpoint).observe(duration)
        response.headers["X-Response-Time"] = f"{duration:.4f}s"
        response.headers["X-Request-ID"] = request.headers.get("X-Request-ID", "")
        return response

    # ── Global Exception Handler ──────────────────────────────────
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        logger.error(
            "unhandled_exception",
            path=request.url.path,
            method=request.method,
            error=str(exc),
            exc_info=True,
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error", "path": request.url.path},
        )

    # ── Routers ───────────────────────────────────────────────────
    api_prefix = "/api/v1"
    app.include_router(reviews.router, prefix=api_prefix, tags=["Reviews"])
    app.include_router(query.router, prefix=api_prefix, tags=["Query"])
    app.include_router(dashboard.router, prefix=api_prefix, tags=["Dashboard"])
    app.include_router(trends.router, prefix=api_prefix, tags=["Trends"])
    app.include_router(themes.router, prefix=api_prefix, tags=["Themes"])
    app.include_router(evidence.router, prefix=api_prefix, tags=["Evidence"])
    app.include_router(health.router, prefix="", tags=["Health"])
    app.include_router(executive.router, prefix=api_prefix, tags=["Executive Summary"])
    app.include_router(products.router, prefix=api_prefix, tags=["Products"])

    # ── Prometheus Metrics Endpoint ───────────────────────────────
    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)

    return app


app = create_app()
