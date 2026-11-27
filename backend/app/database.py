"""Request-scoped PostgreSQL connection lifecycle."""

import psycopg
from psycopg.rows import dict_row

from backend.app.config import database_settings


def get_connection():
    """Yield a connection; close it and roll back on request errors."""
    dsn, options = database_settings()
    with psycopg.connect(dsn, row_factory=dict_row, **options) as connection:
        yield connection
