"""Recommendation responses distinguish model output from unavailable profiles."""

from typing import Literal
from pydantic import BaseModel
from backend.app.products.schemas import ProductCard


class RecommendationPage(BaseModel):
    items: list[ProductCard]
    strategy: Literal["lightgcn", "sasrectext"] | None
    reason: Literal["known_user", "guest", "unknown_user"]
    has_more: bool
