"""
Reviews API — upload and manage customer reviews.

Endpoints:
  POST /reviews/upload         — Single or bulk review upload
  POST /reviews/upload/csv     — Upload reviews from CSV file
  GET  /reviews/{review_id}    — Get a single review
  GET  /reviews/               — List reviews with filters
"""
import csv
import io
import uuid
from datetime import datetime
from typing import List, Optional

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.pipeline.orchestrator import PipelineOrchestrator
from app.models.product import Product
from app.models.review import Review, ReviewStatus
from app.schemas.review import BulkReviewUpload, RawReviewInput, ReviewResponse, UploadResponse

router = APIRouter()
logger = structlog.get_logger(__name__)


@router.post(
    "/reviews/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload reviews for processing",
    description="Upload one or more customer reviews. Triggers the full processing pipeline.",
)
async def upload_reviews(
    payload: BulkReviewUpload,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> UploadResponse:
    """
    Accept a batch of reviews and trigger the processing pipeline.
    Processing runs asynchronously — returns immediately with trace_id.
    """
    # Validate product exists
    product_stmt = select(Product).where(Product.id == payload.product_id)
    product_result = await db.execute(product_stmt)
    product = product_result.scalar_one_or_none()

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product {payload.product_id} not found. Create the product first.",
        )

    logger.info(
        "api.upload.received",
        product_id=str(payload.product_id),
        review_count=len(payload.reviews),
    )

    # Ensure all reviews have the product_id set
    for review in payload.reviews:
        review.product_id = payload.product_id

    # Run pipeline in background
    trace_id = str(uuid.uuid4())
    background_tasks.add_task(
        _run_pipeline_background,
        product_id=str(payload.product_id),
        reviews=payload.reviews,
        trace_id=trace_id,
    )

    return UploadResponse(
        success=True,
        message=f"Received {len(payload.reviews)} reviews. Processing pipeline started.",
        trace_id=trace_id,
        processed=0,
        spam=0,
        duplicates=0,
        translated=0,
        review_ids=[],
    )


@router.post(
    "/reviews/upload/csv",
    response_model=UploadResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload reviews from CSV file",
    description="Upload a CSV file containing reviews. Required columns: text, rating. Optional: date, location, source.",
)
async def upload_csv(
    product_id: uuid.UUID = Form(...),
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: AsyncSession = Depends(get_db),
) -> UploadResponse:
    """Parse CSV and trigger pipeline."""
    if not file.filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV files are supported.",
        )

    # Validate product
    product_stmt = select(Product).where(Product.id == product_id)
    product_result = await db.execute(product_stmt)
    if not product_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Product not found.")

    content = await file.read()
    try:
        reader = csv.DictReader(io.StringIO(content.decode("utf-8")))
    except Exception:
        raise HTTPException(status_code=400, detail="Could not parse CSV file.")

    reviews = []
    required_columns = {"text"}
    rows = list(reader)

    if not rows:
        raise HTTPException(status_code=400, detail="CSV file is empty.")

    columns = set(rows[0].keys()) if rows else set()
    if not required_columns.issubset(columns):
        raise HTTPException(
            status_code=400,
            detail=f"CSV must contain columns: {required_columns}. Found: {columns}",
        )

    for i, row in enumerate(rows[:10000]):  # Cap at 10K reviews per upload
        text = row.get("text", "").strip()
        if not text:
            continue
        try:
            rating_raw = row.get("rating")
            rating = float(rating_raw) if rating_raw else None
            date_raw = row.get("date") or row.get("review_date")
            review_date = datetime.fromisoformat(date_raw) if date_raw else None
        except (ValueError, TypeError):
            rating = None
            review_date = None

        reviews.append(RawReviewInput(
            product_id=product_id,
            text=text,
            rating=rating,
            source=row.get("source"),
            location=row.get("location"),
            reviewer_id=row.get("reviewer_id"),
            review_date=review_date,
        ))

    if not reviews:
        raise HTTPException(status_code=400, detail="No valid reviews found in CSV.")

    trace_id = str(uuid.uuid4())
    background_tasks.add_task(
        _run_pipeline_background,
        product_id=str(product_id),
        reviews=reviews,
        trace_id=trace_id,
    )

    return UploadResponse(
        success=True,
        message=f"Parsed {len(reviews)} reviews from CSV. Processing started.",
        trace_id=trace_id,
        processed=0,
        spam=0,
        duplicates=0,
        translated=0,
        review_ids=[],
    )


@router.get(
    "/reviews/{review_id}",
    response_model=ReviewResponse,
    summary="Get a single review",
)
async def get_review(
    review_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ReviewResponse:
    stmt = select(Review).where(Review.id == review_id)
    result = await db.execute(stmt)
    review = result.scalar_one_or_none()

    if not review:
        raise HTTPException(status_code=404, detail="Review not found.")

    return ReviewResponse.model_validate(review)


@router.get(
    "/reviews/",
    response_model=List[ReviewResponse],
    summary="List reviews with filters",
)
async def list_reviews(
    product_id: Optional[uuid.UUID] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> List[ReviewResponse]:
    stmt = select(Review)
    if product_id:
        stmt = stmt.where(Review.product_id == product_id)
    if status_filter:
        stmt = stmt.where(Review.status == status_filter)
    stmt = stmt.order_by(Review.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(stmt)
    reviews = result.scalars().all()
    return [ReviewResponse.model_validate(r) for r in reviews]


async def _run_pipeline_background(product_id: str, reviews: List[RawReviewInput], trace_id: str) -> None:
    """Background task to run the full processing pipeline."""
    from app.core.database import AsyncSessionLocal
    async with AsyncSessionLocal() as db:
        try:
            orchestrator = PipelineOrchestrator(db)
            await orchestrator.process_reviews(product_id=product_id, raw_reviews=reviews)
            await db.commit()
            logger.info("pipeline.background_complete", trace_id=trace_id)
        except Exception as e:
            await db.rollback()
            logger.error("pipeline.background_failed", trace_id=trace_id, error=str(e))
