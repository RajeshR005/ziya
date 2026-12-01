from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.deps import get_db
from app.models import Product

router = APIRouter(tags=["Category"])


@router.get("/categories", description="This Route is for Categories")
def get_categories(db: Session = Depends(get_db)):
    categories = (
        db.query(Product.category)
        .filter(Product.status == 1, Product.category.isnot(None))
        .distinct()
        .all()
    )
    return sorted({row.category for row in categories if row.category})
