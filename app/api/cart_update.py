from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.deps import get_current_user, get_db
from app.models import Cart, Product, User

router = APIRouter(tags=["Order Management"])


@router.post("/cart_update", description="This Route is for Updating the items in the cart")
def update_cart(
    cart_item_id: int,
    quantity: int,
    user_data: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if quantity < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quantity cannot be negative. Use 0 to remove an item.",
        )

    cart_item = (
        db.query(Cart)
        .filter(Cart.id == cart_item_id, Cart.user_id == user_data.id)
        .first()
    )
    if not cart_item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Cart item not found.",
        )

    if quantity == 0:
        db.delete(cart_item)
        db.commit()
        return {
            "status": 1,
            "msg": "Item removed from cart.",
            "cart_item_id": cart_item_id,
            "quantity": 0,
        }

    product = (
        db.query(Product)
        .filter(Product.id == cart_item.product_id, Product.status == 1)
        .first()
    )
    if not product:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product is no longer available.",
        )

    available_stock = product.stock_quantity or 0
    if available_stock <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This product is currently out of stock.",
        )

    if quantity > available_stock:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Requested quantity ({quantity}) exceeds available stock ({available_stock}).",
        )

    cart_item.quantity = quantity
    db.commit()
    return {
        "status": 1,
        "msg": "Item updated successfully.",
        "cart_item_id": cart_item_id,
        "quantity": quantity,
    }
