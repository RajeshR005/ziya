from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.deps import get_db
from app.models import Product

router = APIRouter(tags=["Products"])


@router.get("/get_all_products", description="This Route is for getting all the products")
def get_products_all(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    products = (
        db.query(Product)
        .filter(Product.status == 1)
        .order_by(Product.id.asc())
        .offset(offset)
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
        for item in products
    ]
