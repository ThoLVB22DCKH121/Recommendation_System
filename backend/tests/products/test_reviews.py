"""Kiểm tra API review theo parent_asin và SQL phân trang trên bảng tạm."""
import os
from datetime import datetime, timezone
from unittest.mock import patch

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from backend.app.main import app
from backend.app.core.db import get_connection
from backend.app.products.repository import list_reviews


def test_reviews_http_contract_and_validation():
    """Đầu vào: row review và query HTTP. Đầu ra: đúng response, truyền ID/bộ lọc, chặn giá trị sai."""
    app.dependency_overrides[get_connection] = lambda: None
    row = dict(review_id=10, user_id='USER', rating=5, title=None, text=None,
               reviewed_at=datetime(2024, 1, 2, tzinfo=timezone.utc), helpful_vote=0, verified_purchase=False)
    with TestClient(app) as client, patch('backend.app.products.repository.list_reviews', return_value=([row], 11)) as query:
        response = client.get('/api/products/PRODUCT-A/reviews?page=2&page_size=5&rating=5')
        assert response.status_code == 200
        query.assert_called_once_with(None, 'PRODUCT-A', page=2, page_size=5, rating=5)
        body = response.json()
        assert body['total_pages'] == 3
        assert body['items'][0]['review_id'] == 10
        assert body['items'][0]['text'] is None
        for invalid in ['page=0', 'page_size=0', 'page_size=51', 'rating=0', 'rating=6', 'rating=4.5']:
            assert client.get('/api/products/PRODUCT-A/reviews?' + invalid).status_code == 422


@pytest.mark.skipif(not os.getenv('TEST_DATABASE_URL'), reason='Set TEST_DATABASE_URL')
def test_reviews_sql_filters_product_and_rating_and_preserves_tied_order():
    """Đầu vào: review hai sản phẩm, ngày trùng, sao khác. Đầu ra: không lẫn sản phẩm, trang ổn định."""
    with psycopg.connect(os.environ['TEST_DATABASE_URL'], row_factory=dict_row) as connection:
        # Bảng TEMP che bảng thật trong kết nối này; không chỉnh sửa dữ liệu ứng dụng.
        connection.execute("""CREATE TEMP TABLE reviews (
            review_id bigint, parent_asin text, user_id text, rating numeric,
            title text, text text, reviewed_at timestamptz, helpful_vote int, verified_purchase boolean)""")
        for review_id, product, rating, date in [(1, 'A', 5, '2024-01-01'), (2, 'A', 4, '2024-02-01'), (3, 'A', 5, '2024-02-01'), (4, 'B', 5, '2024-03-01')]:
            connection.execute("INSERT INTO reviews VALUES (%s,%s,'USER',%s,NULL,NULL,%s,0,false)", (review_id, product, rating, date))
        connection.commit()
        rows, total = list_reviews(connection, 'A', page_size=2)
        assert total == 3
        assert [row['review_id'] for row in rows] == [3, 2]
        connection.rollback()
        rows, total = list_reviews(connection, 'A', page_size=2, page=2)
        assert total == 3 and [row['review_id'] for row in rows] == [1]
        connection.rollback()
        rows, total = list_reviews(connection, 'A', rating=5)
        assert total == 2 and [row['review_id'] for row in rows] == [3, 1]
        connection.rollback()
        assert list_reviews(connection, 'A', rating=1) == ([], 0)
        connection.rollback()
        assert list_reviews(connection, "A' OR 1=1 --") == ([], 0)
