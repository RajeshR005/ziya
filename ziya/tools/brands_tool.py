from langchain.tools import tool

from ziya.tools.http_client import api_get


@tool
def get_all_brands():
    """
    Retrieve all active product brands available in the catalog.

    Use this tool before calling `filter_products` when a brand name is
    ambiguous or needs verification against the catalog.
    """
    return api_get("/brands")
