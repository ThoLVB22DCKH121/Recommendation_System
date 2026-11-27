"""Automatic guest recommendations and explicitly enabled dataset-user demos."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
import psycopg

from backend.app.config import recommendation_demo_enabled
from backend.app.database import get_connection
from backend.app.recommendations.schemas import DemoSettings, DemoUsers, RecommendationPage
from backend.app.recommendations.service import ModelUnavailable, recommend, get_model

router = APIRouter(prefix="/api/recommendations")
logger = logging.getLogger(__name__)


@router.get("/demo-settings", response_model=DemoSettings)
def demo_settings(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return {"enabled": recommendation_demo_enabled()}


@router.get("", response_model=RecommendationPage)
def recommendations(
    response: Response,
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
    limit: Annotated[int, Query(ge=1, le=50)] = 8,
    user_id: Annotated[str | None, Query(min_length=1, max_length=100, pattern=r"^[^\s\x00]+$")] = None,
):
    """Without user_id, serve cold-start ranking; user_id is only a demo override."""
    response.headers["Cache-Control"] = "no-store"
    if user_id and not recommendation_demo_enabled():
        raise HTTPException(status_code=403, detail="Dataset-user demo is disabled")
    try:
        return recommend(connection, user_id, limit)
    except ModelUnavailable:
        logger.exception("Recommendation artifact loading or inference failed")
        raise HTTPException(status_code=503, detail="Recommendation model unavailable") from None


@router.get("/demo-users", response_model=DemoUsers)
def demo_users(
    response: Response,
    q: Annotated[str, Query(max_length=100, pattern=r"^[^\x00]*$")] = "",
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
):
    """Return at most 50 real dataset IDs; never expose this list outside demo mode."""
    if not recommendation_demo_enabled():
        raise HTTPException(status_code=403, detail="Dataset-user demo is disabled")
    response.headers["Cache-Control"] = "no-store"
    try:
        term = q.strip().casefold()
        users = [user for user in get_model().user_indices if term in user.casefold()]
    except ModelUnavailable:
        logger.exception("Demo user list unavailable")
        raise HTTPException(status_code=503, detail="Recommendation model unavailable") from None
    end = offset + 50
    return {"users": users[offset:end], "total": len(users),
            "next_offset": end if end < len(users) else None}
