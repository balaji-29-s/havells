"""
AgentLog model — audit trail for every agent execution.
Used for monitoring, debugging, and hallucination rate tracking.
"""
import uuid
from datetime import datetime

from sqlalchemy import String, Text, Float, Integer, Boolean, DateTime, JSON, Enum, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
import enum

from app.core.database import Base


class AgentStatus(str, enum.Enum):
    SUCCESS = "success"
    FAILED = "failed"
    REFUSED = "refused"      # Evidence insufficient
    PARTIAL = "partial"      # Partial result due to low confidence


class AgentLog(Base):
    __tablename__ = "agent_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Agent identity
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    agent_version: Mapped[str] = mapped_column(String(20), default="1.0.0")

    # Execution context
    trace_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    session_id: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    input_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Result
    status: Mapped[AgentStatus] = mapped_column(
        Enum(AgentStatus), nullable=False, index=True
    )
    output_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Quality metrics
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_grounded: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    hallucination_detected: Mapped[bool] = mapped_column(Boolean, default=False)

    # Performance metrics
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_tokens_used: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_tokens_prompt: Mapped[int | None] = mapped_column(Integer, nullable=True)
    llm_tokens_completion: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Full details for debugging
    agent_metadata: Mapped[dict] = mapped_column(JSON, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    def __repr__(self) -> str:
        return f"<AgentLog agent={self.agent_name!r} status={self.status} trace={self.trace_id!r}>"
