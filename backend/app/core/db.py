"""Pool dùng chung trong lifespan; mỗi request mượn một kết nối."""

from fastapi import Request
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from backend.app.core.config import Settings


def create_pool(settings: Settings):
    """Tạo pool chưa mở để lifespan quản lý tài nguyên.
    """
    dsn, options = settings.database_options()
    return ConnectionPool(dsn, kwargs={**options, 'row_factory': dict_row},
                          min_size=0, max_size=settings.db_pool_max_size, timeout=5, open=False)


def get_connection(request: Request):
    """Mượn kết nối theo request và trả lại pool kể cả khi xảy ra lỗi.
    """
    with request.app.state.db_pool.connection() as connection:
        yield connection
