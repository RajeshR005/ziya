from langchain.tools import tool

from ziya.tools.http_client import api_get


@tool
def get_all_categories():
    """
    Retrieve all active product categories available in the catalog.

    Use this tool before calling `filter_products` when the user's requested
    category might not match exact catalog naming (for example, 'mobiles' ->
    'Smartphone' or 'tvs' -> 'Television').
    """
    return api_get("/categories")
