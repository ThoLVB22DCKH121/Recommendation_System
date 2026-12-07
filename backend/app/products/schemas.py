"""Product response contracts and metadata presentation."""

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


