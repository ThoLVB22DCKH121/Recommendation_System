"""Recommendations for explicitly enabled dataset-user demos."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
import psycopg

from backend.app.core.config import recommendation_demo_enabled
from backend.app.core.db import get_connection
from backend.app.recommendations.schemas import ModelName, RecommendationPage
from backend.app.products.schemas import ProductPage
from backend.app.recommendations.client import ModelUnavailable
from backend.app.recommendations.service import UnknownUser, recommend, interaction_history

router = APIRouter(prefix="/api/recommendations")
logger = logging.getLogger(__name__)


@router.get("", response_model=RecommendationPage)
def recommendations(
    response: Response,
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
    user_id: Annotated[str, Query(min_length=1, max_length=100, pattern=r"^[^\s\x00]+$")],
    limit: Annotated[int, Query(ge=1, le=50)] = 8,
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
    model: ModelName = "lightgcn",
):
    """Cấp một trang khuyến nghị cá nhân; chỉ nhận hồ sơ đã chọn.

    Đầu vào: response, connection; limit: số item/trang; page: trang từ 1; user_id: ID demo bắt buộc.
    Đầu ra: Dict items, strategy, reason, has_more; HTTP 404 nếu ID không tồn tại, 403 nếu tắt demo, 503 nếu mô hình lỗi.
    """
    response.headers["Cache-Control"] = "no-store"
    if not recommendation_demo_enabled():
        raise HTTPException(status_code=403, detail="Dataset-user demo is disabled")
    try:
        return recommend(connection, user_id, limit, offset=(page - 1) * limit, model=model)
    except UnknownUser:
        raise HTTPException(status_code=404, detail="Recommendation user not found") from None
    except ModelUnavailable:
        logger.exception("Recommendation artifact loading or inference failed")
        raise HTTPException(status_code=503, detail="Recommendation model unavailable") from None


@router.get("/history", response_model=ProductPage)
def history(
    response: Response,
    connection: Annotated[psycopg.Connection, Depends(get_connection)],
    user_id: Annotated[str, Query(min_length=1, max_length=100, pattern=r"^[^\s\x00]+$")],
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
    page: Annotated[int, Query(ge=1, le=1000000)] = 1,
):
    """Cấp lịch sử tương tác train LightGCN cho hồ sơ demo.

    Đầu vào: user_id, limit và page; đầu ra: ProductPage, 404 nếu hồ sơ lạ, 503 nếu lỗi service.
    """
    response.headers["Cache-Control"] = "no-store"
    if not recommendation_demo_enabled():
        raise HTTPException(status_code=403, detail="Dataset-user demo is disabled")
    try:
        return interaction_history(connection, user_id, limit, page)
    except UnknownUser:
        raise HTTPException(status_code=404, detail="Recommendation user not found") from None
    except ModelUnavailable:
        logger.exception("Interaction history unavailable")
        raise HTTPException(status_code=503, detail="Recommendation model unavailable") from None
