"""Tạo FastAPI, gắn router, CORS, lifespan và exception handler chung."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool
import psycopg
from psycopg_pool import PoolTimeout

from backend.app.core.config import get_settings
from backend.app.recommendations.client import get_client, close_client
from backend.app.core.db import create_pool
from backend.app.core.errors import database_error_handler
from backend.app.auth.router import router as auth_router
from backend.app.home.router import router as home_router
from backend.app.products.router import router as products_router
from backend.app.recommendations.router import router as recommendations_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Mở pool PostgreSQL và client HTTP khi app khởi động, đóng khi dừng.

    Đầu vào: FastAPI app để lưu db_pool dùng chung.
    Đầu ra: async context manager; giải phóng pool trong finally kể cả khi app lỗi.
    """
    # Tài nguyên dùng chung được tạo theo vòng đời app, không theo từng request.
    pool = create_pool(get_settings())
    app.state.db_pool = pool
    try:
        get_client()
        pool.open()
        yield
    finally:
        # Giải phóng kết nối kể cả khi khởi động hoặc xử lý request gặp lỗi.
        await run_in_threadpool(close_client)
        await run_in_threadpool(pool.close)


settings = get_settings()
# Khai báo HTTP: CORS, lỗi dịch vụ và router của từng nhóm nghiệp vụ.
app = FastAPI(title='Recommendation System API', version='0.1.0', lifespan=lifespan)
app.add_middleware(CORSMiddleware,
                   allow_origins=[origin.strip() for origin in settings.cors_origins.split(',') if origin.strip()],
                   allow_methods=['GET'])
app.add_exception_handler(psycopg.Error, database_error_handler)
app.add_exception_handler(PoolTimeout, database_error_handler)
app.include_router(auth_router)
app.include_router(products_router)
app.include_router(recommendations_router)
app.include_router(home_router)
