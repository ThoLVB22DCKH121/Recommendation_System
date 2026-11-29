"""Endpoint trang chủ, giữ URL hiện có cho frontend."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
import psycopg

from backend.app.core.config import recommendation_demo_enabled
from backend.app.core.db import get_connection
from backend.app.home.schemas import HomeResponse
from backend.app.home.service import home_feed
from backend.app.recommendations.service import ModelUnavailable

router = APIRouter(prefix="/api/recommendations")
logger = logging.getLogger(__name__)


@router.get("/home", response_model=HomeResponse)
def home(
    response: Response,
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
    user_id: Annotated[str | None, Query(min_length=1, max_length=100, pattern=r"^[^\s\x00]+$")] = None,
):
    """Cấp dữ liệu trang chủ và chặn cache hồ sơ.

    Đầu vào: response: đối tượng HTTP; connection: PostgreSQL; user_id: ID demo tùy chọn.
    Đầu ra: Dict HomeResponse; HTTP 403 nếu tắt demo, 503 nếu mô hình lỗi.
    """
    response.headers["Cache-Control"] = "no-store"
    if user_id and not recommendation_demo_enabled():
        raise HTTPException(status_code=403, detail="Dataset-user demo is disabled")
    try:
        return home_feed(connection, user_id)
    except ModelUnavailable:
        logger.exception("Home recommendation model unavailable")
        raise HTTPException(status_code=503, detail="Recommendation model unavailable") from None


