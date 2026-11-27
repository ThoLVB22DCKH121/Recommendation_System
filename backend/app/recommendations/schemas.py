"""Recommendation responses distinguish model output from cold-start ranking."""

from typing import Literal
from pydantic import BaseModel
from backend.app.products.schemas import ProductCard


class RecommendationPage(BaseModel):
    items: list[ProductCard]
    strategy: Literal["lightgcn", "gru4rec", "popular"]
    reason: Literal["known_user", "guest", "unknown_user"]
    selected_model: Literal['lightgcn', 'gru4rec'] = 'lightgcn'
    history_length: int | None = None
    seen_policy: Literal['keep_seen', 'exclude_train_seen', 'not_applicable'] = 'not_applicable'


class DemoSettings(BaseModel):
    enabled: bool


class DemoUsers(BaseModel):
    users: list[str]
    total: int
    next_offset: int | None
