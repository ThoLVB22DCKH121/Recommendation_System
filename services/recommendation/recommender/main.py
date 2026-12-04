"""API nội bộ chỉ cung cấp ID xếp hạng và hồ sơ; không truy cập PostgreSQL."""

from contextlib import asynccontextmanager
import logging
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from recommender.cache import open_cache, close_cache
from recommender.config import get_settings
from recommender.service import ModelUnavailable, get_model, get_ranked_products

logger = logging.getLogger(__name__)


class Ranking(BaseModel):
    parent_asins: list[str] | None


class DemoUsers(BaseModel):
    users: list[str]
    total: int
    next_offset: int | None


@asynccontextmanager
async def lifespan(app):
    """Đầu vào: app. Đầu ra: service sẵn sàng sau khi nạp model; đóng Redis khi dừng."""
    try:
        open_cache(get_settings())
        await run_in_threadpool(get_model)
        yield
    finally:
        await run_in_threadpool(close_cache)


app = FastAPI(title='Recommendation Service', lifespan=lifespan)


@app.exception_handler(ModelUnavailable)
async def model_error(request, exc):
    """Đầu vào: lỗi inference. Đầu ra: HTTP 503 không lộ đường dẫn artifact."""
    logger.error('Recommendation unavailable', exc_info=exc)
    return JSONResponse(status_code=503, content={'detail': 'Recommendation model unavailable'})


@app.get('/health')
def health():
    """Đầu vào: không có. Đầu ra: readiness; model đã nạp trong lifespan trước khi nhận request."""
    return {'status': 'ok'}


@app.get('/v1/ranking', response_model=Ranking)
def ranking(user_id: Annotated[str, Query(min_length=1, max_length=100, pattern=r'^[^\s\x00]+$')]):
    """Đầu vào: user_id. Đầu ra: toàn bộ thứ tự parent_asin để BFF dựng trang và các hàng danh mục."""
    return {'parent_asins': get_ranked_products(user_id)}


@app.get('/v1/users', response_model=DemoUsers)
def users(offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    """Đầu vào: offset. Đầu ra: tối đa 50 user thuộc mapping model cùng trang kế tiếp."""
    ids = list(get_model().user_indices)
    end = offset + 50
    return {'users': ids[offset:end], 'total': len(ids),
            'next_offset': end if end < len(ids) else None}
