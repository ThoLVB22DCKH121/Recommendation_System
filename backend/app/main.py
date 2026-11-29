"""Tạo FastAPI, gắn router, CORS, lifespan và exception handler chung."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
import psycopg
from psycopg_pool import PoolTimeout

from backend.app.core.config import get_settings
from backend.app.core.db import create_pool
from backend.app.core.errors import database_error_handler
from backend.app.home.router import router as home_router
from backend.app.products.router import router as products_router
from backend.app.recommendations.router import router as recommendations_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Mở pool khi app khởi động và đóng khi dừng.

    Đầu vào: FastAPI app để lưu db_pool dùng chung.
    Đầu ra: async context manager; giải phóng pool trong finally kể cả khi app lỗi.
    """
    pool = create_pool(get_settings())
    app.state.db_pool = pool
    try:
        pool.open()
        yield
    finally:
        await run_in_threadpool(pool.close)


settings = get_settings()
app = FastAPI(title='Recommendation System API', version='0.1.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware,
                   allow_origins=[origin.strip() for origin in settings.cors_origins.split(',') if origin.strip()],
                   allow_methods=['GET'])
app.add_exception_handler(psycopg.Error, database_error_handler)
app.add_exception_handler(PoolTimeout, database_error_handler)
app.include_router(products_router)
app.include_router(recommendations_router)
app.include_router(home_router)
