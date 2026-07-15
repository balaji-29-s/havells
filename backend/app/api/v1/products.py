"""
Products API — create and manage Havells products.

Endpoints:
  POST /products           — Create a product
  GET  /products           — List all products
  GET  /products/{id}      — Get single product
  PUT  /products/{id}      — Update product metadata
"""
import uuid
from typing import List, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from app.core.database import get_db
from app.models.product import Product

router = APIRouter()
logger = structlog.get_logger(__name__)


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255)
    category: str = Field(..., min_length=2, max_length=100)
    sub_category: Optional[str] = Field(None, max_length=100)
    sku: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=255)
    category: Optional[str] = Field(None, min_length=2, max_length=100)
    sub_category: Optional[str] = None
    description: Optional[str] = None


class ProductResponse(BaseModel):
    id: uuid.UUID
    name: str
    category: str
    sub_category: Optional[str]
    sku: Optional[str]
    description: Optional[str]
    health_score: Optional[float]
    avg_rating: Optional[float]
    review_count: int
    critical_issue_count: int

    model_config = {"from_attributes": True}


@router.post(
    "/products",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a product",
)
async def create_product(
    body: ProductCreate,
    db: AsyncSession = Depends(get_db),
) -> ProductResponse:
    # Check duplicate SKU
    if body.sku:
        existing = await db.execute(select(Product).where(Product.sku == body.sku))
        if existing.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Product with SKU '{body.sku}' already exists.",
            )

    product = Product(
        name=body.name,
        category=body.category,
        sub_category=body.sub_category,
        sku=body.sku,
        description=body.description,
    )
    db.add(product)
    await db.flush()
    logger.info("api.product_created", product_id=str(product.id), name=product.name)
    return ProductResponse.model_validate(product)


@router.get(
    "/products",
    response_model=List[ProductResponse],
    summary="List all products",
)
async def list_products(
    category: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> List[ProductResponse]:
    stmt = select(Product)
    if category:
        stmt = stmt.where(Product.category == category)
    stmt = stmt.order_by(Product.name).offset(offset).limit(limit)
    result = await db.execute(stmt)
    return [ProductResponse.model_validate(p) for p in result.scalars().all()]


@router.get(
    "/products/{product_id}",
    response_model=ProductResponse,
    summary="Get a single product",
)
async def get_product(
    product_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ProductResponse:
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")
    return ProductResponse.model_validate(product)


@router.put(
    "/products/{product_id}",
    response_model=ProductResponse,
    summary="Update product metadata",
)
async def update_product(
    product_id: uuid.UUID,
    body: ProductUpdate,
    db: AsyncSession = Depends(get_db),
) -> ProductResponse:
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")

    if body.name is not None:
        product.name = body.name
    if body.category is not None:
        product.category = body.category
    if body.sub_category is not None:
        product.sub_category = body.sub_category
    if body.description is not None:
        product.description = body.description

    await db.flush()
    return ProductResponse.model_validate(product)
