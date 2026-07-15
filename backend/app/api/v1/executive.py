"""
Executive Summary API — AI-generated management reports.

POST /executive-summary
"""
import uuid
from pydantic import BaseModel

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.agents.executive_summary_agent import ExecutiveSummaryAgent

router = APIRouter()
logger = structlog.get_logger(__name__)


class SummaryRequest(BaseModel):
    product_id: uuid.UUID
    days: int = 30


@router.post(
    "/executive-summary",
    summary="Generate executive summary report",
    description="Produces an evidence-grounded AI management report for a product over a given period.",
)
async def generate_executive_summary(
    body: SummaryRequest,
    db: AsyncSession = Depends(get_db),
):
    trace_id = str(uuid.uuid4())
    logger.info("api.executive_summary", product_id=str(body.product_id), days=body.days)

    agent = ExecutiveSummaryAgent(db)
    try:
        result = await agent.run(
            input_data={"product_id": str(body.product_id), "days": body.days},
            trace_id=trace_id,
        )
    except Exception as e:
        logger.error("api.executive_summary.failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate executive summary.",
        )

    return result
