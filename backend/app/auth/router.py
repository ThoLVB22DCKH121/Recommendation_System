"""API phục vụ đăng nhập demo bằng hồ sơ có trong mô hình; chưa xác thực mật khẩu."""

import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from backend.app.auth.schemas import DemoUsers
from backend.app.recommendations.client import ModelUnavailable, get_demo_users

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger(__name__)


@router.get("/users", response_model=DemoUsers)
def demo_users(
    response: Response,
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
):
    """Nhận offset và trả một trang hồ sơ demo từ mapping của mô hình."""
    response.headers["Cache-Control"] = "no-store"
    try:
        return get_demo_users(offset)
    except ModelUnavailable:
        logger.exception("Demo user list unavailable")
        raise HTTPException(status_code=503, detail="Recommendation model unavailable") from None
