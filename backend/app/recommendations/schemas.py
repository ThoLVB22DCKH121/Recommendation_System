"""Recommendation responses distinguish model output from cold-start ranking."""

from typing import Literal
from pydantic import BaseModel
from backend.app.products.schemas import ProductCard


class RecommendationPage(BaseModel):
    items: list[ProductCard]
    strategy: Literal["lightgcn", "popular"]
    reason: Literal["known_user", "guest", "unknown_user"]
    has_more: bool


class DemoSettings(BaseModel):
    enabled: bool


class DemoUsers(BaseModel):
    users: list[str]
    total: int
    next_offset: int | None
