from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.deps import get_db
from app.models import Product

router = APIRouter(tags=["Products"])


@router.get("/filter_products/", description="Filter products by brand, category, search query, price, and rating")
def filter_products_route(
    brand: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_rating: Optional[float] = Query(default=None, ge=0, le=5),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_price cannot be greater than max_price.",
        )

    if min_rating is not None and max_rating is not None and min_rating > max_rating:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_rating cannot be greater than max_rating.",
        )

    query = db.query(Product).filter(Product.status == 1)

    if brand is not None and brand.strip():
        query = query.filter(func.lower(Product.brand) == brand.strip().lower())

    if category is not None and category.strip():
        query = query.filter(func.lower(Product.category) == category.strip().lower())

    if search is not None and search.strip():
        terms = [term.strip() for term in search.strip().split() if term.strip()]
        for term in terms:
            pattern = f"%{term}%"
            query = query.filter(
                or_(
                    Product.product_name.ilike(pattern),
                    Product.description.ilike(pattern),
                    Product.brand.ilike(pattern),
                    Product.category.ilike(pattern),
                )
            )

    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)

    if min_rating is not None:
        query = query.filter(Product.average_rating >= min_rating)
    if max_rating is not None:
        query = query.filter(Product.average_rating <= max_rating)

    products_data = query.order_by(Product.id.asc()).offset(offset).limit(limit).all()

    return [
        {
            "product_id": item.id,
            "product_name": item.product_name,
            "brand_name": item.brand,
            "category": item.category,
            "description": item.description,
            "price": item.price,
            "stock_quantity": item.stock_quantity,
            "rating": item.average_rating,
        }
        for item in products_data
    ]
