from langchain.tools import tool

from ziya.tools.http_client import api_get


@tool
def show_cart():
    """
    Retrieve the authenticated user's current shopping cart contents and total.

    Use this tool whenever the user asks to view their cart, check items they
    have added, verify quantities, or see the cart total.
    Do not claim this shows past placed orders — order history is not available.

    Returns `products` (each with `cart_item_id`, `product_id`, `product_name`,
    `brand`, `price`, `quantity`, `line_total`), `un_available_products`,
    `total_items`, and `total_cart_value`.
    """
    return api_get("/get_cart", authenticated=True)


# Backward-compatible Python alias if external imports reference show_orders
show_orders = show_cart
