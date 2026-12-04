"""Kiểm thử nhập review theo dòng, kiểm tra dữ liệu và chạy lại an toàn."""

import json
import os
from pathlib import Path

import psycopg
import pytest

from backend.import_reviews import import_reviews, normalize_review

REVIEW = {"user_id": "user-1", "parent_asin": "parent-1", "asin": "child-ignored",
          "rating": 4.5, "title": "Review", "text": "Content", "timestamp": 1704067200123,
          "helpful_vote": 2, "verified_purchase": True}


def test_normalize_review_uses_parent_and_preserves_timestamp():
    """Đầu vào: asin khác parent_asin, timestamp mili giây. Đầu ra: khóa cha và thời điểm UTC chính xác."""
    row = normalize_review(REVIEW)
    assert row[:2] == ("user-1", "parent-1")
    assert row[5].isoformat() == "2024-01-01T00:00:00.123000+00:00"


@pytest.mark.parametrize("change", [
    {"parent_asin": ""}, {"rating": 0}, {"rating": float("nan")}, {"rating": 4.555},
    {"verified_purchase": "false"}, {"helpful_vote": -1}, {"timestamp": True}, {"text": "bad\0text"},
])
def test_invalid_values_are_rejected(change):
    """Đầu vào: trường review sai kiểu/giá trị. Đầu ra: ValueError trước khi ghi DB."""
    with pytest.raises(ValueError):
        normalize_review({**REVIEW, **change})


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="Set TEST_DATABASE_URL")
def test_import_counts_missing_products_and_is_repeatable(tmp_path):
    """Đầu vào: review cùng user/sản phẩm, JSON sai và thiếu sản phẩm. Đầu ra: nhập đúng, báo lỗi từng dòng, chạy lại không trùng."""
    source = tmp_path / "reviews.jsonl"
    rows = [REVIEW, {**REVIEW, "text": "Second review"}, REVIEW,
            {**REVIEW, "parent_asin": "missing"}, {**REVIEW, "rating": 9}]
    source.write_text("\n".join(json.dumps(row) for row in rows) + "\ninvalid-json\n", encoding="utf-8")
    with psycopg.connect(os.environ["TEST_DATABASE_URL"], autocommit=True) as connection:
        schema = (Path(__file__).resolve().parents[1] / "schema.sql").read_text(encoding="utf-8")
        connection.execute(schema.replace("CREATE TABLE IF NOT EXISTS", "CREATE TEMP TABLE IF NOT EXISTS"))
        connection.execute(
            "INSERT INTO products (parent_asin,title,average_rating,rating_number,categories,"
            "features,description,images,details) VALUES ('parent-1','Game',4,1,'[]','[]','[]','[]','{}')"
        )
        first = import_reviews(connection, source, tmp_path / "first", batch_size=2)
        assert first["status"] == "complete"
        assert (first["rows_read"], first["reviews_added"], first["users_added"],
                first["missing_product"], first["invalid"]) == (6, 3, 1, 1, 2)
        rejected = [json.loads(line) for line in (tmp_path / "first/rejected.jsonl").read_text().splitlines()]
        assert {row["line"] for row in rejected} == {4, 5, 6}
        second = import_reviews(connection, source, tmp_path / "second", batch_size=3)
        assert (second["reviews_added"], second["already_present"], second["users_added"]) == (0, 3, 0)
        assert connection.execute("SELECT count(*) FROM reviews").fetchone()[0] == 3
        assert connection.execute("SELECT DISTINCT parent_asin FROM reviews").fetchall() == [("parent-1",)]
