"""Hợp đồng response trang chủ."""

from typing import Literal
from pydantic import BaseModel
from backend.app.products.schemas import ProductCard


class Section(BaseModel):
    id: str
    title: str
    kind: Literal["category", "recommendations"]
    description: str
    href: str
    items: list[ProductCard]


class FeaturedProduct(ProductCard):
    banner_image_url: str | None = None


class HomeResponse(BaseModel):
    featured: list[FeaturedProduct]
    sections: list[Section]
    reason: Literal["guest", "known_user", "unknown_user"]
