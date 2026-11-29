"""Thêm các cột suy ra và index phục vụ trang chủ; chạy trước khi khởi động API."""

from pathlib import Path

import psycopg

from backend.app.core.config import get_settings
from backend.app.products.catalog_groups import GROUP_SQL, QUALITY_SQL, QUALITY_SCORE_SQL


def migrate_catalog(connection):
    """Bổ sung dữ liệu tính sẵn, không thay đổi metadata gốc.

    Đầu vào: connection PostgreSQL với quyền ALTER TABLE/CREATE INDEX.
    Đầu ra: None; thêm cột generated và index trong transaction của caller.
    Có thể chạy lại; các cột tự cập nhật khi INSERT/UPDATE metadata.
    """
    connection.execute("SET LOCAL lock_timeout = '5s'")
    connection.execute("SET LOCAL statement_timeout = '120s'")
    connection.execute(f'''
        ALTER TABLE products
          ADD COLUMN IF NOT EXISTS catalog_group TEXT GENERATED ALWAYS AS ({GROUP_SQL}) STORED,
          ADD COLUMN IF NOT EXISTS quality_score NUMERIC GENERATED ALWAYS AS ({QUALITY_SCORE_SQL}) STORED,
          ADD COLUMN IF NOT EXISTS home_eligible BOOLEAN GENERATED ALWAYS AS ({QUALITY_SQL}) STORED
    ''')
    connection.execute('''CREATE INDEX IF NOT EXISTS products_home_group_quality_idx
        ON products (catalog_group, quality_score DESC, rating_number DESC, parent_asin)
        WHERE home_eligible AND catalog_group IS NOT NULL''')
    connection.execute('ANALYZE products')


def main():
    """Chuẩn bị schema phục vụ API trên database đã cấu hình.

    Đầu vào: môi trường/backend/.env; schema.sql dùng nếu bảng chưa tồn tại.
    Đầu ra: mã thoát thành công hoặc exception; transaction tự rollback nếu migration lỗi.
    """
    dsn, options = get_settings().database_options()
    with psycopg.connect(dsn, **options) as connection:
        connection.execute(Path(__file__).with_name('schema.sql').read_text(encoding='utf-8'))
        migrate_catalog(connection)
    print('Catalog generated columns and index are ready.')


if __name__ == '__main__':
    main()
