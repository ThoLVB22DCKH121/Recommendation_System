"""API nội bộ chỉ cung cấp ID xếp hạng và hồ sơ; không truy cập PostgreSQL."""

from contextlib import asynccontextmanager
import logging
from typing import Annotated

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from recommender.service import ModelName, ModelUnavailable, get_model, get_ranked_products, get_user_history

logger = logging.getLogger(__name__)


class ProductIds(BaseModel):
    parent_asins: list[str] | None


class DemoUsers(BaseModel):
    users: list[str]
    total: int
    next_offset: int | None


@asynccontextmanager
async def lifespan(app):
    """Đầu vào: app; đầu ra: lifespan nạp ba mô hình trước khi nhận request."""
    await run_in_threadpool(get_model)
    await run_in_threadpool(get_model, 'sasrectext')
    await run_in_threadpool(get_model, 'gru4rec')
    yield


app = FastAPI(title='Recommendation Service', lifespan=lifespan)


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.get('/v1/ranking', response_model=ProductIds)
def ranking(user_id: Annotated[str, Query(min_length=1, max_length=100, pattern=r'^[^\s\x00]+$')], model: ModelName = 'lightgcn'):
    """Đầu vào: user_id và model; đầu ra: ID xếp hạng nguyên thứ tự của model đã chọn."""
    return {'parent_asins': get_ranked_products(user_id, model)}


@app.get('/v1/history', response_model=ProductIds)
def history(user_id: Annotated[str, Query(min_length=1, max_length=100, pattern=r'^[^\s\x00]+$')]):
    """Đầu vào: user_id; đầu ra: các parent_asin train LightGCN, không phụ thuộc model đề xuất."""
    return {'parent_asins': get_user_history(user_id)}


@app.get('/v1/users', response_model=DemoUsers)
def users(offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    ids = list(get_model().user_indices)
    end = offset + 50
    return {'users': ids[offset:end], 'total': len(ids),
            'next_offset': end if end < len(ids) else None}


@app.exception_handler(ModelUnavailable)
def model_unavailable(request, exc):
    """Đầu vào: lỗi mô hình nội bộ; đầu ra: HTTP 503 không lộ đường dẫn artifacts."""
    logger.error('Recommendation model unavailable', exc_info=exc)
    return JSONResponse(status_code=503, content={'detail': 'Recommendation model unavailable'})
