from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.deps import get_current_user, get_db
from app.models import Cart, Product, User

router = APIRouter(tags=["Order Management"])


@router.get("/get_cart", description="This Route is for getting the items from the cart")
def get_cart(
    user_data: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart_rows = db.query(Cart).filter(Cart.user_id == user_data.id).all()
    if not cart_rows:
        return {
            "status": 0,
            "msg": "There are no items in the cart. Go explore products!",
            "products": [],
            "un_available_products": [],
            "total_cart_value": 0.0,
            "total_items": 0,
        }

    cart_items = []
    unavailable_items = []
    total_cart_value = 0.0
    total_items = 0

    for row in cart_rows:
        product = db.query(Product).filter(Product.id == row.product_id).first()
        if not product or product.status != 1:
            unavailable_items.append(
                {
                    "cart_item_id": row.id,
                    "product_id": row.product_id,
                    "product_name": product.product_name if product else "Unavailable product",
                    "quantity": row.quantity,
                    "Availability": "Not Available",
                }
            )
            continue

        line_total = round(float(product.price) * row.quantity, 2)
        cart_items.append(
            {
                "cart_item_id": row.id,
                "product_id": product.id,
                "product_name": product.product_name,
                "brand": product.brand,
                "price": float(product.price),
                "quantity": row.quantity,
                "line_total": line_total,
                "stock_quantity": product.stock_quantity,
            }
        )
        total_cart_value += line_total
        total_items += row.quantity

    return {
        "status": 1,
        "products": cart_items,
        "un_available_products": unavailable_items,
        "total_cart_value": round(total_cart_value, 2),
        "total_items": total_items,
    }
