"""Product response contracts and metadata presentation."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel


class ProductCard(BaseModel):
    parent_asin: str
    title: str
    store: str | None
    main_category: str | None
    average_rating: float
    rating_number: int
    price: Decimal | None
    images: list[dict[str, Any]]


class ProductDetail(ProductCard):
    categories: list[str]
    features: list[str]
    description: list[str]
    details: dict[str, Any]


class ProductPage(BaseModel):
    items: list[ProductCard]
    page: int
    page_size: int
    total: int
    total_pages: int



class ProductReview(BaseModel):
    review_id: int
    user_id: str
    rating: float
    title: str | None
    text: str | None
    reviewed_at: datetime
    helpful_vote: int
    verified_purchase: bool


class ReviewPage(BaseModel):
    items: list[ProductReview]
    page: int
    page_size: int
    total: int
    total_pages: int
