"""API nội bộ chỉ cung cấp ID xếp hạng và hồ sơ; không truy cập PostgreSQL."""

from contextlib import asynccontextmanager
import logging
from typing import Annotated
from typing import Literal

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from recommender.service import get_model, get_ranked_products

logger = logging.getLogger(__name__)


class Ranking(BaseModel):
    parent_asins: list[str] | None
    strategy: Literal['lightgcn', 'sasrectext']


class DemoUsers(BaseModel):
    users: list[str]
    total: int
    next_offset: int | None


@asynccontextmanager
async def lifespan(app):
    await run_in_threadpool(get_model)
    yield


app = FastAPI(title='Recommendation Service', lifespan=lifespan)


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.get('/v1/ranking', response_model=Ranking)
def ranking(user_id: Annotated[str, Query(min_length=1, max_length=100, pattern=r'^[^\s\x00]+$')]):
    """Đầu vào: user_id. Đầu ra: thứ tự parent_asin và tên mô hình để BFF phân trang gợi ý."""
    return {'parent_asins': get_ranked_products(user_id), 'strategy': get_model().strategy}


@app.get('/v1/users', response_model=DemoUsers)
def users(offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    ids = list(get_model().user_indices)
    end = offset + 50
    return {'users': ids[offset:end], 'total': len(ids),
            'next_offset': end if end < len(ids) else None}
