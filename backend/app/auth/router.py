"""API phục vụ đăng nhập demo bằng hồ sơ có trong mô hình; chưa xác thực mật khẩu."""

import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from backend.app.core.config import recommendation_demo_enabled
from backend.app.auth.schemas import DemoSettings, DemoUsers
from backend.app.recommendations.client import ModelUnavailable, get_demo_users

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger(__name__)


@router.get("/settings", response_model=DemoSettings)
def demo_settings(response: Response):
    """Thông báo trạng thái bật/tắt chọn hồ sơ demo.

    Đầu vào: response: đối tượng HTTP để gắn header no-store.
    Đầu ra: Dict {enabled: bool}.
    """
    response.headers["Cache-Control"] = "no-store"
    return {"enabled": recommendation_demo_enabled()}


@router.get("/users", response_model=DemoUsers)
def demo_users(
    response: Response,
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
):
    """Lấy danh sách người dùng trong mapping để chọn hồ sơ demo.

    Đầu vào: response: HTTP; offset: vị trí bắt đầu từ 0.
    Đầu ra: Dict users tối đa 50 ID, total, next_offset (None nếu hết); HTTP 403/503 nếu demo tắt/mô hình lỗi.
    """
    if not recommendation_demo_enabled():
        raise HTTPException(status_code=403, detail="Dataset-user demo is disabled")
    response.headers["Cache-Control"] = "no-store"
    try:
        return get_demo_users(offset)
    except ModelUnavailable:
        logger.exception("Demo user list unavailable")
        raise HTTPException(status_code=503, detail="Recommendation model unavailable") from None
