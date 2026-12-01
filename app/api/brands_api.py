from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.deps import get_db
from app.models import Product

router = APIRouter(tags=["Brands"])


@router.get("/brands", description="This Route is for Brand")
def get_brands(db: Session = Depends(get_db)):
    brands = (
        db.query(Product.brand)
        .filter(Product.status == 1, Product.brand.isnot(None))
        .distinct()
        .all()
    )
    return sorted({row.brand for row in brands if row.brand})
