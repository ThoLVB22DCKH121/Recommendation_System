"""HTTP client tới Recommendation Service; backend không nạp model."""

from functools import lru_cache

import httpx
from pydantic import BaseModel

from backend.app.core.config import get_settings
from backend.app.auth.schemas import DemoUsers
from backend.app.recommendations.schemas import ModelName


class ModelUnavailable(RuntimeError):
    """Dịch vụ khuyến nghị không sẵn sàng; router chuyển thành HTTP 503."""


class ProductIds(BaseModel):
    parent_asins: list[str] | None


@lru_cache(maxsize=1)
def get_client():
    settings = get_settings()
    return httpx.Client(base_url=settings.recommendation_service_url,
                        timeout=settings.recommendation_service_timeout, trust_env=False)


def close_client():
    get_client().close()
    get_client.cache_clear()


def _get(path, params, schema):
    try:
        response = get_client().get(path, params=params)
        response.raise_for_status()
        return schema.model_validate(response.json())
    except (httpx.HTTPError, ValueError) as exc:
        raise ModelUnavailable('Recommendation service unavailable') from exc


def get_ranked_products(user_id, model: ModelName = 'lightgcn'):
    """Đầu vào: user_id và model; đầu ra: danh sách ID từ đúng mô hình được chọn."""
    return _get('/v1/ranking', {'user_id': user_id, 'model': model}, ProductIds).parent_asins


def get_user_history(user_id):
    """Đầu vào: user_id; đầu ra: parent_asin từ train LightGCN, None nếu không có hồ sơ."""
    return _get('/v1/history', {'user_id': user_id}, ProductIds).parent_asins


def get_demo_users(offset):
    """Đầu vào: offset đã kiểm tra. Đầu ra: một trang hồ sơ từ mapping của service khuyến nghị."""
    return _get('/v1/users', {'offset': offset}, DemoUsers).model_dump()
