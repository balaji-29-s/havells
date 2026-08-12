"""
Pipeline Orchestrator — LangGraph-based multi-agent workflow.

Coordinates the full review processing pipeline:
  Ingestion → Metadata → Theme → AspectSentiment → Embedding
  → Trend → BusinessImpact → Recommendation → HealthScore
"""
import uuid
from typing import Any, Dict, List, Optional, TypedDict

import structlog
from langgraph.graph import StateGraph, END
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.health_score_service import recompute_product_health
from app.agents.ingestion_agent import IngestionAgent
from app.agents.metadata_agent import MetadataAgent
from app.agents.theme_agent import ThemeAgent
from app.agents.aspect_sentiment_agent import AspectSentimentAgent
from app.agents.embedding_agent import EmbeddingAgent
from app.agents.trend_agent import TrendAgent
from app.agents.business_impact_agent import BusinessImpactAgent
from app.agents.recommendation_agent import RecommendationAgent

logger = structlog.get_logger(__name__)


class PipelineState(TypedDict):
    """Shared state passed between pipeline nodes."""
    product_id: str
    trace_id: str
    raw_reviews: List[Any]

    # Outputs from each stage
    ingestion_result: Optional[Dict]
    metadata_result: Optional[Dict]
    theme_result: Optional[Dict]
    aspect_result: Optional[Dict]
    embedding_result: Optional[Dict]
    trend_result: Optional[Dict]
    impact_result: Optional[Dict]
    recommendation_result: Optional[Dict]

    # Pipeline control
    errors: List[str]
    completed_stages: List[str]


class PipelineOrchestrator:
    """
    Orchestrates the full review processing pipeline via LangGraph.
    Each node is an agent with a single responsibility.
    Errors in one stage don't block subsequent stages (fault tolerance).
    """

    def __init__(self, db: AsyncSession):
        self.db = db
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph workflow."""
        workflow = StateGraph(PipelineState)

        workflow.add_node("ingest", self._run_ingestion)
        workflow.add_node("enrich_metadata", self._run_metadata)
        workflow.add_node("discover_themes", self._run_themes)
        workflow.add_node("analyze_aspects", self._run_aspect_sentiment)
        workflow.add_node("generate_embeddings", self._run_embeddings)
        workflow.add_node("compute_trends", self._run_trends)
        workflow.add_node("score_impact", self._run_business_impact)
        workflow.add_node("generate_recommendations", self._run_recommendations)
        workflow.add_node("recompute_health", self._run_health_score)

        workflow.set_entry_point("ingest")
        workflow.add_edge("ingest", "enrich_metadata")
        workflow.add_edge("enrich_metadata", "discover_themes")
        workflow.add_edge("discover_themes", "analyze_aspects")
        workflow.add_edge("analyze_aspects", "generate_embeddings")
        workflow.add_edge("generate_embeddings", "compute_trends")
        workflow.add_edge("compute_trends", "score_impact")
        workflow.add_edge("score_impact", "generate_recommendations")
        workflow.add_edge("generate_recommendations", "recompute_health")
        workflow.add_edge("recompute_health", END)

        return workflow.compile()

    async def process_reviews(self, product_id: str, raw_reviews: List[Any]) -> Dict:
        """Run the full pipeline for a batch of reviews."""
        trace_id = str(uuid.uuid4())
        log = logger.bind(trace_id=trace_id, product_id=product_id)
        log.info("pipeline.start", review_count=len(raw_reviews))

        initial_state: PipelineState = {
            "product_id": product_id,
            "trace_id": trace_id,
            "raw_reviews": raw_reviews,
            "ingestion_result": None,
            "metadata_result": None,
            "theme_result": None,
            "aspect_result": None,
            "embedding_result": None,
            "trend_result": None,
            "impact_result": None,
            "recommendation_result": None,
            "errors": [],
            "completed_stages": [],
        }

        final_state = await self.graph.ainvoke(initial_state)

        log.info(
            "pipeline.complete",
            stages=final_state.get("completed_stages", []),
            errors=len(final_state.get("errors", [])),
        )

        return {
            "trace_id": trace_id,
            "product_id": product_id,
            "stages": final_state.get("completed_stages", []),
            "errors": final_state.get("errors", []),
            "ingestion": final_state.get("ingestion_result"),
            "themes": final_state.get("theme_result"),
            "aspects": final_state.get("aspect_result"),
            "embeddings": final_state.get("embedding_result"),
            "trends": final_state.get("trend_result"),
            "impact": final_state.get("impact_result"),
            "recommendations": final_state.get("recommendation_result"),
        }

    # ── Agent Node Wrappers ───────────────────────────────────────

    async def _run_ingestion(self, state: PipelineState) -> PipelineState:
        try:
            agent = IngestionAgent(self.db)
            result = await agent.run(
                input_data=state["raw_reviews"],
                trace_id=state["trace_id"],
            )
            state["ingestion_result"] = result
            state["completed_stages"].append("ingestion")
        except Exception as e:
            state["errors"].append(f"ingestion: {str(e)}")
            logger.error("pipeline.ingestion_failed", error=str(e))
        return state

    async def _run_metadata(self, state: PipelineState) -> PipelineState:
        try:
            agent = MetadataAgent(self.db)
            result = await agent.run(
                input_data={"product_id": state["product_id"]},
                trace_id=state["trace_id"],
            )
            state["metadata_result"] = result
            state["completed_stages"].append("metadata")
        except Exception as e:
            state["errors"].append(f"metadata: {str(e)}")
        return state

    async def _run_themes(self, state: PipelineState) -> PipelineState:
        try:
            agent = ThemeAgent(self.db)
            result = await agent.run(
                input_data={"product_id": state["product_id"]},
                trace_id=state["trace_id"],
            )
            state["theme_result"] = result
            state["completed_stages"].append("themes")
        except Exception as e:
            state["errors"].append(f"themes: {str(e)}")
        return state

    async def _run_aspect_sentiment(self, state: PipelineState) -> PipelineState:
        try:
            agent = AspectSentimentAgent(self.db)
            result = await agent.run(
                input_data={"product_id": state["product_id"]},
                trace_id=state["trace_id"],
            )
            state["aspect_result"] = result
            state["completed_stages"].append("aspect_sentiment")
        except Exception as e:
            state["errors"].append(f"aspect_sentiment: {str(e)}")
        return state

    async def _run_embeddings(self, state: PipelineState) -> PipelineState:
        try:
            agent = EmbeddingAgent(self.db)
            result = await agent.run(
                input_data={"product_id": state["product_id"], "include_themes": True},
                trace_id=state["trace_id"],
            )
            state["embedding_result"] = result
            state["completed_stages"].append("embeddings")
        except Exception as e:
            state["errors"].append(f"embeddings: {str(e)}")
        return state

    async def _run_trends(self, state: PipelineState) -> PipelineState:
        try:
            agent = TrendAgent(self.db)
            result = await agent.run(
                input_data={"product_id": state["product_id"], "days_back": 365},
                trace_id=state["trace_id"],
            )
            state["trend_result"] = result
            state["completed_stages"].append("trends")
        except Exception as e:
            state["errors"].append(f"trends: {str(e)}")
        return state

    async def _run_business_impact(self, state: PipelineState) -> PipelineState:
        try:
            agent = BusinessImpactAgent(self.db)
            result = await agent.run(
                input_data={"product_id": state["product_id"]},
                trace_id=state["trace_id"],
            )
            state["impact_result"] = result
            state["completed_stages"].append("business_impact")
        except Exception as e:
            state["errors"].append(f"business_impact: {str(e)}")
        return state

    async def _run_recommendations(self, state: PipelineState) -> PipelineState:
        """Generate recommendations. Skipped gracefully if no Gemini API key."""
        try:
            from app.agents.retrieval_agent import RetrievalAgent
            from app.schemas.query import QueryFilters
            from app.config import get_settings
            settings = get_settings()

            # Skip if no API key configured
            if not settings.gemini_api_key or settings.gemini_api_key == "your_gemini_api_key_here":
                logger.warning("pipeline.recommendations_skipped_no_api_key")
                state["recommendation_result"] = {
                    "refused": True,
                    "reason": "no_api_key",
                    "recommendations": [],
                }
                state["completed_stages"].append("recommendations_skipped")
                return state

            # Retrieve evidence for recommendation generation
            retrieval = RetrievalAgent(self.db)
            evidence_result = await retrieval.run(
                input_data={
                    "query": "major product issues problems complaints defects",
                    "filters": QueryFilters(product_id=state["product_id"]),
                    "top_k": 20,
                },
                trace_id=state["trace_id"],
            )
            evidence = evidence_result.get("evidence", [])

            theme_result = state.get("theme_result") or {}
            theme_names = theme_result.get("themes", [])
            themes_for_rec = [{"name": t} for t in theme_names] if isinstance(theme_names, list) else []

            agent = RecommendationAgent(self.db)
            result = await agent.run(
                input_data={
                    "product_id": state["product_id"],
                    "evidence": evidence,
                    "themes": themes_for_rec,
                    "aspects": [],
                },
                trace_id=state["trace_id"],
            )
            state["recommendation_result"] = result
            state["completed_stages"].append("recommendations")
        except Exception as e:
            state["errors"].append(f"recommendations: {str(e)}")
            logger.error("pipeline.recommendations_failed", error=str(e))
        return state

    async def _run_health_score(self, state: PipelineState) -> PipelineState:
        try:
            score = await recompute_product_health(self.db, state["product_id"])
            state["completed_stages"].append("health_score")
            logger.info("pipeline.health_score_updated", score=score)
        except Exception as e:
            state["errors"].append(f"health_score: {str(e)}")

        # Always invalidate dashboard cache so UI reflects new data immediately
        try:
            from app.core.redis_client import get_redis_client
            redis = await get_redis_client()
            await redis.delete("dashboard:overview")
            logger.info("pipeline.cache_invalidated")
        except Exception as e:
            logger.warning("pipeline.cache_invalidation_failed", error=str(e))

        return state
