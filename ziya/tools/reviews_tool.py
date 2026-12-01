from langchain.tools import tool
from pydantic import BaseModel, Field

from ziya.tools.http_client import api_post


class ProductReviewsInput(BaseModel):
    product_ids: list[int] = Field(
        ...,
        min_length=1,
        max_length=20,
        description="List of numeric product IDs to fetch reviews for.",
    )


@tool(args_schema=ProductReviewsInput)
def get_product_reviews(product_ids: list[int]):
    """
    Fetch customer reviews for one or more products by their product IDs.

    Use this tool when comparing reviews across multiple products or when the user
    specifically asks for reviews of multiple items. For a single product's full
    details and reviews together, `one_product_details` can also be used.

    Returns a list of reviews with `product_id`, `product_name`, `review`, and `rating`.
    """
    result = api_post("/get_reviews", json_body=product_ids)
    if isinstance(result, list) and not result:
        return {"reviews": [], "msg": "No reviews found for the requested product(s)."}
    return result
