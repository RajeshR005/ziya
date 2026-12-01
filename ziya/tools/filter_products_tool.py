from typing import Optional

from langchain.tools import tool
from pydantic import BaseModel, Field

from ziya.tools.http_client import api_get


class FilterProductsInput(BaseModel):
    brand: Optional[str] = Field(
        default=None,
        description="Exact catalog brand name (e.g., 'Samsung', 'Apple', 'Asus'). Call get_all_brands if unsure.",
    )
    category: Optional[str] = Field(
        default=None,
        description="Exact catalog category name (e.g., 'Smartphone', 'Laptop', 'Headphones'). Call get_all_categories if unsure.",
    )
    search: Optional[str] = Field(
        default=None,
        description="Keyword(s) to match in product name or description (e.g., 'gaming', 'RTX', '5G', 'AMOLED', 'M4').",
    )
    min_price: Optional[float] = Field(
        default=None, ge=0, description="Minimum price in INR (>= 0)."
    )
    max_price: Optional[float] = Field(
        default=None, ge=0, description="Maximum price in INR (>= 0)."
    )
    min_rating: Optional[float] = Field(
        default=None, ge=0, le=5, description="Minimum average rating (0 to 5)."
    )
    max_rating: Optional[float] = Field(
        default=None, ge=0, le=5, description="Maximum average rating (0 to 5)."
    )


@tool(args_schema=FilterProductsInput)
def filter_products(
    brand: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    max_rating: Optional[float] = None,
):
    """
    Search and filter active products in the catalog.

    Use this tool whenever the user wants to browse, search, or filter products by
    brand, category, keyword (such as 'gaming', 'RTX', '5G'), price range, or rating.
    Also use this tool first to find a product's `product_id` when the user asks
    about a product by name.

    Do not invent category or brand names; consult get_all_categories or
    get_all_brands when unsure. For subtypes like 'gaming laptop', use
    category='Laptop' together with search='gaming'.

    Returns a list of matching products with `product_id`, `product_name`,
    `brand_name`, `category`, `description`, `price`, `stock_quantity`, and `rating`.
    """
    result = api_get(
        "/filter_products/",
        params={
            "brand": brand,
            "category": category,
            "search": search,
            "min_price": min_price,
            "max_price": max_price,
            "min_rating": min_rating,
            "max_rating": max_rating,
        },
    )
    if isinstance(result, list) and not result:
        return {"products": [], "msg": "No matching products found for the given filters."}
    return result
