"""Automatic guest recommendations and explicitly enabled dataset-user demos."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
import psycopg

from backend.app.core.config import recommendation_demo_enabled
from backend.app.core.db import get_connection
from backend.app.recommendations.schemas import DemoSettings, DemoUsers, RecommendationPage
from backend.app.recommendations.service import ModelUnavailable, recommend, get_model

router = APIRouter(prefix="/api/recommendations")
logger = logging.getLogger(__name__)


@router.get("/demo-settings", response_model=DemoSettings)
def demo_settings(response: Response):
    """Thông báo trạng thái bật/tắt chọn hồ sơ demo.

    Đầu vào: response: đối tượng HTTP để gắn header no-store.
    Đầu ra: Dict {enabled: bool}.
    """
    response.headers["Cache-Control"] = "no-store"
    return {"enabled": recommendation_demo_enabled()}


@router.get("", response_model=RecommendationPage)
def recommendations(
    response: Response,
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
    limit: Annotated[int, Query(ge=1, le=50)] = 8,
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
    user_id: Annotated[str | None, Query(min_length=1, max_length=100, pattern=r"^[^\s\x00]+$")] = None,
):
    """Cấp một trang khuyến nghị cá nhân hoặc phổ biến.

    Đầu vào: response, connection; limit: số item/trang; page: trang từ 1; user_id: ID demo tùy chọn.
    Đầu ra: Dict items, strategy, reason, has_more; HTTP 403 nếu tắt demo, 503 nếu mô hình lỗi.
    """
    response.headers["Cache-Control"] = "no-store"
    if user_id and not recommendation_demo_enabled():
        raise HTTPException(status_code=403, detail="Dataset-user demo is disabled")
    try:
        return recommend(connection, user_id, limit, offset=(page - 1) * limit)
    except ModelUnavailable:
        logger.exception("Recommendation artifact loading or inference failed")
        raise HTTPException(status_code=503, detail="Recommendation model unavailable") from None


@router.get("/demo-users", response_model=DemoUsers)
def demo_users(
    response: Response,
    q: Annotated[str, Query(max_length=100, pattern=r"^[^\x00]*$")] = "",
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
):
    """Tìm người dùng trong mapping để chọn hồ sơ demo.

    Đầu vào: response: HTTP; q: chuỗi tìm user_id; offset: vị trí bắt đầu từ 0.
    Đầu ra: Dict users tối đa 50 ID, total, next_offset (None nếu hết); HTTP 403/503 nếu demo tắt/mô hình lỗi.
    """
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
