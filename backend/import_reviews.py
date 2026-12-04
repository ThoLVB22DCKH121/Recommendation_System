"""Nhập review JSONL theo lô; không thay đổi metadata hoặc artifact model."""

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import time

import psycopg

from backend.app.core.config import PROJECT_DIR, get_settings


def normalize_review(row):
    """Kiểm tra một review trước khi ghi DB.

    Đầu vào: object JSON có user_id, parent_asin, rating, timestamp và nội dung.
    Đầu ra: tuple dữ liệu review; ValueError nếu dữ liệu không hợp lệ, không dùng asin.
    """
    if not isinstance(row, dict):
        raise ValueError("expected_object")
    identifiers = []
    # ID từ nguồn là khóa liên kết; không thay parent_asin bằng asin của biến thể.
    for key in ("user_id", "parent_asin"):
        value = row.get(key)
        if not isinstance(value, str) or not value.strip() or "\0" in value:
            raise ValueError("invalid_" + key)
        identifiers.append(value)
    try:
        rating = Decimal(str(row.get("rating")))
        if not rating.is_finite() or not 1 <= rating <= 5 or rating != rating.quantize(Decimal("0.01")):
            raise ValueError("invalid_rating")
    except InvalidOperation:
        raise ValueError("invalid_rating") from None
    # Nguồn Amazon dùng mili giây; chuyển về UTC trước khi ghi TIMESTAMPTZ.
    timestamp = row.get("timestamp")
    if type(timestamp) is not int:
        raise ValueError("invalid_timestamp")
    try:
        reviewed_at = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=timestamp)
    except OverflowError:
        raise ValueError("invalid_timestamp") from None
    text_fields = []
    for key in ("title", "text"):
        value = row.get(key)
        if value is not None and (not isinstance(value, str) or "\0" in value):
            raise ValueError("invalid_" + key)
        text_fields.append(value)
    votes = row.get("helpful_vote")
    if type(votes) is not int or not 0 <= votes <= 2147483647:
        raise ValueError("invalid_helpful_vote")
    verified = row.get("verified_purchase")
    if type(verified) is not bool:
        raise ValueError("invalid_verified_purchase")
    return (*identifiers, rating, *text_fields, reviewed_at, votes, verified)


def write_batch(connection, rows):
    """Ghi một lô vào users/reviews trong cùng transaction.

    Đầu vào: kết nối không có transaction đang mở; rows gồm số dòng, source_key và tuple chuẩn hóa.
    Đầu ra: (số review thêm, số user thêm, list dòng thiếu sản phẩm); không ghi dòng thiếu parent_asin.
    """
    with connection.transaction():
        # COPY vào bảng tạm để ghi theo lô; toàn bộ lô cùng commit hoặc rollback.
        connection.execute("SET LOCAL statement_timeout = '120s'")
        connection.execute("TRUNCATE review_import_stage")
        with connection.cursor().copy("COPY review_import_stage FROM STDIN") as copy:
            for row in rows:
                copy.write_row(row)
        # Tách dòng thiếu sản phẩm ra báo cáo thay vì tạo metadata giả.
        missing = connection.execute(
            "SELECT s.source_line, s.parent_asin FROM review_import_stage s "
            "LEFT JOIN products p USING (parent_asin) WHERE p.parent_asin IS NULL"
        ).fetchall()
        # Bỏ dòng đã nhập trước khi ghi để chạy lại không cập nhật index/sequence hàng triệu lần.
        connection.execute(
            "DELETE FROM review_import_stage s USING reviews r WHERE r.source_key = s.source_key"
        )
        # Tạo user trước review để thỏa khóa ngoại; ON CONFLICT giữ khả năng chạy lại.
        users_added = connection.execute(
            "INSERT INTO users (user_id) SELECT DISTINCT s.user_id FROM review_import_stage s "
            "JOIN products p USING (parent_asin) ON CONFLICT (user_id) DO NOTHING"
        ).rowcount
        added = connection.execute(
            "INSERT INTO reviews (source_key, user_id, parent_asin, rating, title, text, "
            "reviewed_at, helpful_vote, verified_purchase) "
            "SELECT s.source_key, s.user_id, s.parent_asin, s.rating, s.title, s.text, "
            "s.reviewed_at, s.helpful_vote, s.verified_purchase FROM review_import_stage s "
            "JOIN products p USING (parent_asin) ON CONFLICT (source_key) DO NOTHING"
        ).rowcount
    return added, users_added, missing


def import_reviews(connection, source, report_dir, batch_size=5000):
    """Đọc file, nhập theo lô và ghi báo cáo đối soát.

    Đầu vào: kết nối autocommit, đường dẫn JSONL, thư mục báo cáo mới và kích thước lô.
    Đầu ra: dict thống kê; lưu summary.json và rejected.jsonl. Các lô đã commit giữ nguyên nếu bị gián đoạn.
    Chạy lại cùng file sẽ bỏ qua source_key đã có; không gộp review cùng user/sản phẩm.
    """
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    source = Path(source)
    report_dir = Path(report_dir)
    report_dir.mkdir(parents=True, exist_ok=False)
    stamp = source.stat()
    # Hash + số dòng định danh review ổn định giữa các lần chạy cùng file.
    print("Hashing source file...", flush=True)
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    summary = {"source": str(source.resolve()), "source_sha256": digest, "source_bytes": stamp.st_size,
               "status": "running", "rows_read": 0, "reviews_added": 0, "users_added": 0,
               "already_present": 0, "invalid": 0, "missing_product": 0}
    reasons = Counter()
    started = time.monotonic()
    # Bảng staging chỉ tồn tại trong kết nối import, không thêm bảng nghiệp vụ.
    connection.execute(
        "CREATE TEMP TABLE review_import_stage (source_line BIGINT, source_key TEXT, user_id TEXT, "
        "parent_asin TEXT, rating NUMERIC, title TEXT, text TEXT, reviewed_at TIMESTAMPTZ, "
        "helpful_vote INTEGER, verified_purchase BOOLEAN)"
    )
    try:
        with source.open("rb") as stream, (report_dir / "rejected.jsonl").open("w", encoding="utf-8") as rejected:
            batch = []
            # Đọc từng dòng để không giữ cả file nhiều GB trong RAM.
            for line_number, line in enumerate(stream, 1):
                summary["rows_read"] = line_number
                try:
                    normalized = normalize_review(json.loads(line))
                except (ValueError, UnicodeDecodeError) as exc:
                    reason = "invalid_json" if isinstance(exc, (json.JSONDecodeError, UnicodeDecodeError)) else str(exc)
                    reasons[reason] += 1
                    summary["invalid"] += 1
                    rejected.write(json.dumps({"line": line_number, "reason": reason}) + "\n")
                else:
                    batch.append((line_number, f"{digest}:{line_number}", *normalized))
                if line_number % batch_size == 0:
                    flush_batch(connection, batch, summary, rejected)
                    batch.clear()
                    save_summary(report_dir, summary, reasons, started)
                    print(json.dumps(summary), flush=True)
            flush_batch(connection, batch, summary, rejected)
        # File đổi giữa chừng sẽ làm source_key không còn đại diện cho dữ liệu đã đọc.
        final_stamp = source.stat()
        if (final_stamp.st_size, final_stamp.st_mtime_ns) != (stamp.st_size, stamp.st_mtime_ns):
            raise RuntimeError("Source changed during import; inspect committed batches before retrying")
        assert summary["rows_read"] == sum(summary[key] for key in
                                          ("reviews_added", "already_present", "invalid", "missing_product"))
        summary["status"] = "complete"
    except Exception:
        summary["status"] = "failed"
        raise
    finally:
        save_summary(report_dir, summary, reasons, started)
        connection.execute("DROP TABLE review_import_stage")
    return summary


def flush_batch(connection, batch, summary, rejected):
    """Đầu vào: lô hợp lệ, thống kê và file báo cáo. Đầu ra: cập nhật bộ đếm sau commit, ghi dòng thiếu sản phẩm."""
    if not batch:
        return
    added, users_added, missing = write_batch(connection, batch)
    summary["reviews_added"] += added
    summary["users_added"] += users_added
    summary["missing_product"] += len(missing)
    summary["already_present"] += len(batch) - len(missing) - added
    for line, parent_asin in missing:
        rejected.write(json.dumps({"line": line, "parent_asin": parent_asin, "reason": "missing_product"}) + "\n")
    rejected.flush()


def save_summary(report_dir, summary, reasons, started):
    """Đầu vào: thư mục, thống kê, nguyên nhân lỗi và giờ bắt đầu. Đầu ra: cập nhật summary.json trên đĩa."""
    summary["invalid_reasons"] = dict(reasons)
    summary["elapsed_seconds"] = round(time.monotonic() - started, 1)
    (report_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    """Đầu vào: CLI và backend/.env. Đầu ra: nhập review, in thống kê; lỗi trả mã thoát khác 0."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=PROJECT_DIR / "ml/metadata/Video_Games.jsonl")
    parser.add_argument("--batch-size", type=int, default=5000)
    parser.add_argument("--report-dir", type=Path, default=PROJECT_DIR / "work/review-import" /
                        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    args = parser.parse_args()
    dsn, options = get_settings().database_options()
    with psycopg.connect(dsn, **options, autocommit=True) as connection:
        result = import_reviews(connection, args.source, args.report_dir, args.batch_size)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
