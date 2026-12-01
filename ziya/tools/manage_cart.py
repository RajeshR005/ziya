from typing import Literal, Optional

from langchain.tools import tool
from pydantic import BaseModel, Field

from ziya.tools.http_client import api_get, api_post


class ManageCartInput(BaseModel):
    action: Literal["add", "update", "remove"] = Field(
        ...,
        description="Cart operation: 'add' a new product, 'update' item quantity, or 'remove' an item.",
    )
    product_id: Optional[int] = Field(
        default=None,
        gt=0,
        description="Numeric product ID (required for 'add'; optional fallback for 'update'/'remove').",
    )
    quantity: Optional[int] = Field(
        default=None,
        ge=0,
        description="Quantity (>= 1 for 'add', >= 0 for 'update', where 0 removes the item).",
    )
    cart_item_id: Optional[int] = Field(
        default=None,
        gt=0,
        description="Numeric cart_item_id from the user's cart (used for 'update' or 'remove').",
    )


def _resolve_cart_item_id(product_id: Optional[int]) -> tuple[Optional[int], Optional[dict]]:
    """Look up cart_item_id by product_id from the current user's cart."""
    if product_id is None:
        return None, {
            "error": True,
            "msg": "Please provide cart_item_id or product_id to identify the cart item.",
        }
    cart_data = api_get("/get_cart", authenticated=True)
    if isinstance(cart_data, dict) and cart_data.get("error"):
        return None, cart_data
    for item in cart_data.get("products", []):
        if item.get("product_id") == product_id:
            return item.get("cart_item_id"), None
    return None, {
        "error": True,
        "msg": "That product is not currently in your cart.",
    }


@tool(args_schema=ManageCartInput)
def manage_cart_items(
    action: Literal["add", "update", "remove"],
    product_id: Optional[int] = None,
    quantity: Optional[int] = None,
    cart_item_id: Optional[int] = None,
):
    """
    Add, update, or remove items in the authenticated user's shopping cart.

    Actions:
    - 'add': Requires `product_id` (and optional `quantity`, defaults to 1).
    - 'update': Requires `quantity` (>= 0) and `cart_item_id` (or `product_id` to look it up).
      Setting `quantity=0` removes the item.
    - 'remove': Requires `cart_item_id` (or `product_id` to look it up) and removes the item.

    Only confirm a cart change to the user when the returned response has `status == 1`.
    If `error_type == 'authentication_required'`, tell the user to sign in first.
    """
    if action == "add":
        if product_id is None:
            return {"error": True, "msg": "product_id is required to add a product to the cart."}
        qty = 1 if quantity is None else quantity
        if qty <= 0:
            return {"error": True, "msg": "Quantity to add must be at least 1."}
        return api_post(
            "/cart",
            params={"product_id": product_id, "quantity": qty},
            authenticated=True,
        )

    if action == "update":
        if quantity is None:
            return {"error": True, "msg": "quantity is required when updating a cart item."}
        if quantity < 0:
            return {"error": True, "msg": "Quantity cannot be negative. Use 0 or action='remove' to delete."}
        target_cart_item_id = cart_item_id
        if target_cart_item_id is None:
            target_cart_item_id, err = _resolve_cart_item_id(product_id)
            if err:
                return err
        return api_post(
            "/cart_update",
            params={"cart_item_id": target_cart_item_id, "quantity": quantity},
            authenticated=True,
        )

    if action == "remove":
        target_cart_item_id = cart_item_id
        if target_cart_item_id is None:
            target_cart_item_id, err = _resolve_cart_item_id(product_id)
            if err:
                return err
        return api_post(
            "/cart_update",
            params={"cart_item_id": target_cart_item_id, "quantity": 0},
            authenticated=True,
        )

    return {"error": True, "msg": "Unsupported cart action. Use 'add', 'update', or 'remove'."}
