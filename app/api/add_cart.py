from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.deps import get_current_user, get_db
from app.models import Cart, Product, User

router = APIRouter(tags=["Order Management"])


@router.post(
    "/cart",
    status_code=status.HTTP_201_CREATED,
    description="This route is used to add items to the cart",
)
def add_cart(
    product_id: int,
    quantity: Optional[int] = None,
    db: Session = Depends(get_db),
    user_data: User = Depends(get_current_user),
):
    qty = 1 if quantity is None else quantity
    if qty <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quantity must be at least 1.",
        )

    product = (
        db.query(Product)
        .filter(Product.id == product_id, Product.status == 1)
        .first()
    )
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product is not available.",
        )

    available_stock = product.stock_quantity or 0
    if available_stock <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This product is currently out of stock.",
        )

    existing_item = (
        db.query(Cart)
        .filter(Cart.product_id == product_id, Cart.user_id == user_data.id)
        .first()
    )
    if existing_item:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Product is already in cart (cart_item_id={existing_item.id}, "
                f"quantity={existing_item.quantity}). Update its quantity instead."
            ),
        )

    if qty > available_stock:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Requested quantity ({qty}) exceeds available stock ({available_stock}).",
        )

    new_item = Cart(
        user_id=user_data.id,
        product_id=product_id,
        quantity=qty,
    )
    try:
        db.add(new_item)
        db.commit()
        db.refresh(new_item)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Product is already in cart.",
        )

    return {
        "status": 1,
        "msg": "Product added to cart.",
        "cart_item_id": new_item.id,
        "product_id": product_id,
        "quantity": qty,
    }
