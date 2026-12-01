from langchain.tools import tool
from pydantic import BaseModel, Field

from ziya.tools.http_client import api_get


class OneProductInput(BaseModel):
    product_id: int = Field(..., gt=0, description="Numeric ID of the product to inspect.")


@tool(args_schema=OneProductInput)
def one_product_details(product_id: int):
    """
    Retrieve complete details and customer reviews for a single product by ID.

    Use this tool when the user asks for full specifications, stock availability,
    ratings, or reviews for a specific product whose `product_id` is known from
    earlier search results. If `product_id` is not known yet, call
    `filter_products` first to look up the product.

    Returns `product_id`, `product_name`, `brand_name`, `category`, `description`,
    `price`, `stock_quantity`, `in_stock`, `availability`, `rating`, `review_count`,
    and `user_reviews`.
    """
    return api_get(f"/get_one_product/{product_id}")
