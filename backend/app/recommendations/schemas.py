"""Recommendation responses distinguish model output from unavailable profiles."""

from typing import Literal
from pydantic import BaseModel
from backend.app.products.schemas import ProductCard


ModelName = Literal["lightgcn", "sasrectext", "gru4rec"]


class RecommendationPage(BaseModel):
    items: list[ProductCard]
    strategy: ModelName | None
    reason: Literal["known_user", "guest", "unknown_user"]
    has_more: bool
