"""HTTP client tới Recommendation Service; backend không nạp model."""

from functools import lru_cache
from typing import Literal

import httpx
from pydantic import BaseModel

from backend.app.core.config import get_settings
from backend.app.auth.schemas import DemoUsers


class ModelUnavailable(RuntimeError):
    """Dịch vụ khuyến nghị không sẵn sàng; router chuyển thành HTTP 503."""


class Ranking(BaseModel):
    parent_asins: list[str] | None
    strategy: Literal['lightgcn', 'sasrectext'] = 'lightgcn'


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


def get_ranked_products(user_id):
    """Đầu vào: user_id hoặc None. Đầu ra: thứ tự parent_asin theo chính sách mô hình; None nếu khách/ID lạ."""
    ranking = get_ranking(user_id)
    return ranking.parent_asins if ranking is not None else None


def get_ranking(user_id):
    """Đầu vào: ID demo hoặc None. Đầu ra: thứ tự và tên mô hình thực tế từ service; khách trả None."""
    if not user_id:
        return None
    return _get('/v1/ranking', {'user_id': user_id}, Ranking)


def get_demo_users(offset):
    """Đầu vào: offset đã kiểm tra. Đầu ra: một trang hồ sơ từ mapping của service khuyến nghị."""
    return _get('/v1/users', {'offset': offset}, DemoUsers).model_dump()
