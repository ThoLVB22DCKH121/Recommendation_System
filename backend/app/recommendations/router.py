"""Recommendations for explicitly enabled dataset-user demos."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
import psycopg

from backend.app.core.config import recommendation_demo_enabled
from backend.app.core.db import get_connection
from backend.app.recommendations.schemas import RecommendationPage
from backend.app.recommendations.service import ModelUnavailable, recommend

router = APIRouter(prefix="/api/recommendations")
logger = logging.getLogger(__name__)


@router.get("", response_model=RecommendationPage)
def recommendations(
    response: Response,
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
    limit: Annotated[int, Query(ge=1, le=50)] = 8,
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
    user_id: Annotated[str | None, Query(min_length=1, max_length=100, pattern=r"^[^\s\x00]+$")] = None,
):
    """Cấp một trang khuyến nghị cá nhân; khách chưa có hồ sơ nhận danh sách rỗng.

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
