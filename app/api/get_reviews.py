from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.deps import get_db
from app.models import Product, Review

router = APIRouter(tags=["Reviews"])


@router.post("/get_reviews", description="This is Route to get the reviews for the products")
def get_reviews(
    reviews_li: list[int] = Body(..., description="List of product IDs"),
    db: Session = Depends(get_db),
):
    if not reviews_li:
        return []
    if len(reviews_li) > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot query reviews for more than 50 products at once.",
        )

    rows = (
        db.query(Review, Product.product_name)
        .join(Product, Review.product_id == Product.id)
        .filter(Product.status == 1, Review.product_id.in_(reviews_li))
        .order_by(Review.product_id.asc(), Review.id.asc())
        .all()
    )
    return [
        {
            "product_id": review.product_id,
            "product_name": product_name,
            "review": review.review_text,
            "rating": review.rating,
        }
        for review, product_name in rows
    ]
