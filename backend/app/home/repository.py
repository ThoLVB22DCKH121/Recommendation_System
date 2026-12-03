"""Truy vấn trang chủ từ cột tính sẵn và index; không nạp mô hình."""

from backend.app.home.constants import ROW_SIZE


def fetch_candidates(connection, seen, ranked):
    """Lấy sản phẩm theo thứ tự mô hình, không có danh sách thay thế.

    Đầu vào: connection dict-row; seen: list parent_asin train; ranked: list parent_asin hoặc None.
    Đầu ra: tối đa ROW_SIZE item mỗi nhóm; chỉ đọc metadata đầy đủ sau khi chọn ID.
    Không lọc rating hoặc trộn thêm item vào kết quả mô hình; ranked=[] trả rỗng.
    """
    if not ranked:
        return []
    return connection.execute(
        '''WITH ranked AS MATERIALIZED (
          SELECT p.parent_asin, p.catalog_group, r.position
          FROM unnest(%s::text[]) WITH ORDINALITY AS r(parent_asin, position)
          JOIN products p ON p.parent_asin = r.parent_asin
          WHERE NOT (p.parent_asin = ANY(%s))
        ), personal AS (
          SELECT parent_asin, row_number() OVER (
            PARTITION BY catalog_group ORDER BY position) AS slot FROM ranked
        ), selected AS (
          SELECT parent_asin FROM personal WHERE slot <= %s
        ) SELECT p.parent_asin, p.title, p.store, p.main_category, p.average_rating,
                 p.rating_number, p.price, p.images, p.catalog_group,
                 r.position AS model_position
          FROM selected s JOIN products p USING (parent_asin)
          LEFT JOIN ranked r ON r.parent_asin = p.parent_asin
          ORDER BY r.position''',
        (ranked, seen, ROW_SIZE),
    ).fetchall()
