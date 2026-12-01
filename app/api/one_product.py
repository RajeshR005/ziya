from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.deps import get_db
from app.models import Product, Review

router = APIRouter(tags=["Products"])


@router.get("/get_one_product/{product_id}", description="This Route is for one product at a time")
def get_one_product(product_id: int, db: Session = Depends(get_db)):
    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.status == 1)
        .first()
    )
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This product is currently not available.",
        )

    review_rows = db.query(Review).filter(Review.product_id == product_id).all()
    reviews = [
        {"rating": rev.rating, "review": rev.review_text}
        for rev in review_rows
    ]

    stock_qty = product.stock_quantity or 0
    return {
        "product_id": product.id,
        "product_name": product.product_name,
        "brand_name": product.brand,
        "category": product.category,
        "description": product.description,
        "price": product.price,
        "stock_quantity": stock_qty,
        "in_stock": stock_qty > 0,
        "availability": "In Stock" if stock_qty > 0 else "Out of Stock",
        "rating": product.average_rating,
        "review_count": len(reviews),
        "user_reviews": reviews,
    }
