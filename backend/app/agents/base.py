"""
Base Agent — all agents inherit from this class.
Provides structured logging, timing, and AgentLog persistence.
"""
import time
import uuid
from abc import ABC, abstractmethod
from typing import Any, Optional

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.agent_log import AgentLog, AgentStatus


class BaseAgent(ABC):
    """
    Abstract base class for all Havells agents.
    Every agent must:
      1. Define agent_name
      2. Implement _execute()
      3. Never generate answers without evidence
    """

    agent_name: str = "base_agent"
    agent_version: str = "1.0.0"

    def __init__(self, db: AsyncSession):
        self.db = db
        self.logger = structlog.get_logger(self.agent_name)

    async def run(
        self,
        input_data: Any,
        trace_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> Any:
        """
        Execute the agent with full observability.
        Logs every run to AgentLog table.
        """
        trace_id = trace_id or str(uuid.uuid4())
        start_time = time.perf_counter()

        log = self.logger.bind(trace_id=trace_id, agent=self.agent_name)
        log.info("agent.start", input_type=type(input_data).__name__)

        status = AgentStatus.SUCCESS
        output = None
        error_msg = None
        confidence = None
        evidence_count = None
        is_grounded = None
        llm_tokens = None

        try:
            result = await self._execute(input_data, trace_id=trace_id)
            output = result

            # Extract metrics from result if available
            if isinstance(result, dict):
                confidence = result.get("confidence")
                evidence_count = result.get("evidence_count")
                is_grounded = result.get("is_grounded")
                llm_tokens = result.get("llm_tokens_used")
                if result.get("refused"):
                    status = AgentStatus.REFUSED

            log.info(
                "agent.success",
                latency_ms=int((time.perf_counter() - start_time) * 1000),
            )

        except Exception as exc:
            status = AgentStatus.FAILED
            error_msg = str(exc)
            log.error("agent.failed", error=error_msg, exc_info=True)
            raise

        finally:
            latency_ms = int((time.perf_counter() - start_time) * 1000)
            agent_log = AgentLog(
                agent_name=self.agent_name,
                agent_version=self.agent_version,
                trace_id=trace_id,
                session_id=session_id,
                input_summary=self._summarize_input(input_data),
                status=status,
                output_summary=self._summarize_output(output),
                error_message=error_msg,
                confidence=confidence,
                evidence_count=evidence_count,
                is_grounded=is_grounded,
                hallucination_detected=False,
                latency_ms=latency_ms,
                llm_tokens_used=llm_tokens,
            )
            self.db.add(agent_log)
            # Flush without commit — caller manages transaction
            await self.db.flush()

        return output

    @abstractmethod
    async def _execute(self, input_data: Any, trace_id: str) -> Any:
        """Agent-specific logic. Must be implemented by subclass."""
        ...

    def _summarize_input(self, input_data: Any) -> str:
        """Create a short summary of input for logging."""
        if isinstance(input_data, str):
            return input_data[:200]
        if isinstance(input_data, dict):
            return str(list(input_data.keys()))
        if isinstance(input_data, list):
            return f"list[{len(input_data)}]"
        return type(input_data).__name__

    def _summarize_output(self, output: Any) -> Optional[str]:
        if output is None:
            return None
        if isinstance(output, dict):
            return str(list(output.keys()))[:200]
        if isinstance(output, list):
            return f"list[{len(output)}]"
        return str(output)[:200]
