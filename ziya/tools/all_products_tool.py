from langchain.tools import tool

from ziya.tools.http_client import api_get


@tool
def all_products_details():
    """
    Retrieve a list of active products in the catalog.

    Prefer `filter_products` when the user specifies any brand, category,
    keyword, price, or rating filter. Use this only when a broad catalog overview
    with no filters is needed.
    """
    return api_get("/get_all_products")
