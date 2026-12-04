"""HTTP client tới Recommendation Service; backend không nạp model hoặc Redis."""

from functools import lru_cache

import httpx
from pydantic import BaseModel

from backend.app.core.config import get_settings
from backend.app.recommendations.schemas import DemoUsers


class ModelUnavailable(RuntimeError):
    """Dịch vụ khuyến nghị không sẵn sàng; router chuyển thành HTTP 503."""


class Ranking(BaseModel):
    parent_asins: list[str] | None


@lru_cache(maxsize=1)
def get_client():
    """Đầu vào: cấu hình URL/timeout. Đầu ra: HTTP client dùng chung, không tự retry."""
    settings = get_settings()
    return httpx.Client(base_url=settings.recommendation_service_url,
                        timeout=settings.recommendation_service_timeout, trust_env=False)


def close_client():
    """Đầu vào: không có. Đầu ra: đóng pool HTTP và xóa client khi backend dừng."""
    get_client().close()
    get_client.cache_clear()


def _get(path, params, schema):
    """Đầu vào: path, query và schema nội bộ. Đầu ra: response đã parse; lỗi mạng/hợp đồng thành 503."""
    try:
        response = get_client().get(path, params=params)
        response.raise_for_status()
        return schema.model_validate(response.json())
    except (httpx.HTTPError, ValueError) as exc:
        raise ModelUnavailable('Recommendation service unavailable') from exc


def get_ranked_products(user_id):
    """Đầu vào: user_id hoặc None. Đầu ra: thứ tự parent_asin đã loại train; None nếu khách/ID lạ."""
    if not user_id:
        return None
    return _get('/v1/ranking', {'user_id': user_id}, Ranking).parent_asins


def get_demo_users(offset):
    """Đầu vào: offset đã kiểm tra. Đầu ra: một trang hồ sơ từ mapping của service khuyến nghị."""
    return _get('/v1/users', {'offset': offset}, DemoUsers).model_dump()
