"""Kiểm thử schema user/review trên bảng tạm, không thay đổi dữ liệu thật."""

import os
from pathlib import Path

import psycopg
import pytest

pytestmark = pytest.mark.skipif(not os.getenv('TEST_DATABASE_URL'), reason='Set TEST_DATABASE_URL')


@pytest.fixture
def connection():
    """Đầu vào: TEST_DATABASE_URL. Đầu ra: kết nối với ba bảng tạm và dữ liệu tối thiểu; đóng kết nối sau test."""
    with psycopg.connect(os.environ['TEST_DATABASE_URL']) as conn:
        schema = (Path(__file__).resolve().parents[1] / 'schema.sql').read_text(encoding='utf-8')
        schema = schema.replace('CREATE TABLE IF NOT EXISTS', 'CREATE TEMP TABLE IF NOT EXISTS')
        conn.execute(schema)
        conn.execute(schema)
        conn.execute("INSERT INTO users (user_id) VALUES ('demo-user')")
        conn.execute(
            "INSERT INTO products (parent_asin, title, average_rating, rating_number, "
            "categories, features, description, images, details) "
            "VALUES ('parent-product', 'Game', 4.5, 10, '[]', '[]', '[]', '[]', '{}')"
        )
        yield conn


def add_review(connection, source_key='file-v1:1', user_id='demo-user',
               parent_asin='parent-product', rating=4.5, helpful_vote=0):
    """Đầu vào: kết nối và giá trị review. Đầu ra: ID mới; chỉ ghi vào bảng tạm của test."""
    return connection.execute(
        "INSERT INTO reviews (source_key, user_id, parent_asin, rating, reviewed_at, "
        "helpful_vote, verified_purchase) VALUES (%s, %s, %s, %s, "
        "'2024-01-01T00:00:00Z', %s, true) RETURNING review_id",
        (source_key, user_id, parent_asin, rating, helpful_vote),
    ).fetchone()[0]


def test_review_identity_allows_multiple_reviews_per_user_product(connection):
    """Đầu vào: hai dòng nguồn cùng user, sản phẩm và thời gian. Đầu ra: hai ID riêng, liên kết đúng parent_asin."""
    first = add_review(connection)
    second = add_review(connection, source_key='file-v1:2')
    assert first != second
    rows = connection.execute(
        "SELECT r.review_id, p.parent_asin, u.user_id FROM reviews r "
        "JOIN products p USING (parent_asin) JOIN users u USING (user_id) ORDER BY r.review_id"
    ).fetchall()
    assert rows == [(first, 'parent-product', 'demo-user'), (second, 'parent-product', 'demo-user')]


def test_same_source_record_is_rejected(connection):
    """Đầu vào: nhập lại cùng source_key. Đầu ra: lỗi UNIQUE, review cũ còn nguyên."""
    add_review(connection)
    with pytest.raises(psycopg.errors.UniqueViolation), connection.transaction():
        add_review(connection)
    assert connection.execute('SELECT count(*) FROM reviews').fetchone()[0] == 1


@pytest.mark.parametrize('values', [
    {'user_id': 'missing-user'},
    {'parent_asin': 'child-asin-not-in-products'},
])
def test_review_requires_existing_user_and_parent_product(connection, values):
    """Đầu vào: khóa ngoại không có trong bảng cha. Đầu ra: từ chối review, không tạo dữ liệu mồ côi."""
    with pytest.raises(psycopg.errors.ForeignKeyViolation), connection.transaction():
        add_review(connection, **values)


@pytest.mark.parametrize('values', [
    {'rating': 0}, {'rating': 6}, {'helpful_vote': -1}, {'source_key': ' '},
])
def test_invalid_review_values_are_rejected(connection, values):
    """Đầu vào: rating, số phiếu hoặc khóa nguồn sai. Đầu ra: lỗi CHECK."""
    with pytest.raises(psycopg.errors.CheckViolation), connection.transaction():
        add_review(connection, **values)


@pytest.mark.parametrize('statement', [
    "DELETE FROM users WHERE user_id = 'demo-user'",
    "DELETE FROM products WHERE parent_asin = 'parent-product'",
])
def test_deleting_parent_does_not_cascade_to_reviews(connection, statement):
    """Đầu vào: xóa user/sản phẩm đang có review. Đầu ra: từ chối xóa và giữ review."""
    add_review(connection)
    with pytest.raises(psycopg.errors.ForeignKeyViolation), connection.transaction():
        connection.execute(statement)
    assert connection.execute('SELECT count(*) FROM reviews').fetchone()[0] == 1
