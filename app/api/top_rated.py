from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.deps import get_db
from app.models import Product

router = APIRouter(tags=["Top-Rated"])


@router.get("/top_rated", description="This Route is for top rated active products")
def top_rated_products(
    min_rating: float = Query(default=4.5, ge=0, le=5),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    top_rated = (
        db.query(Product)
        .filter(Product.status == 1, Product.average_rating >= min_rating)
        .order_by(Product.average_rating.desc(), Product.id.asc())
        .limit(limit)
        .all()
    )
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
        for item in top_rated
    ]
