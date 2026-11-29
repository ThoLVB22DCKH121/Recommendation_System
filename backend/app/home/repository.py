"""Truy vấn trang chủ từ cột tính sẵn và index; không nạp mô hình."""

from backend.app.home.constants import ROW_SIZE
from backend.app.products.catalog_groups import GROUP_TITLES


def fetch_affinity(connection, seen):
    """Lấy nhóm của các sản phẩm từng tương tác trong train.

    Đầu vào: connection dict-row và list ASIN seen.
    Đầu ra: list {catalog_group}; [] nếu seen rỗng, không tính lại taxonomy.
    """
    if not seen:
        return []
    return connection.execute(
        'SELECT catalog_group FROM products WHERE parent_asin = ANY(%s)', (seen,),
    ).fetchall()


def fetch_candidates(connection, seen, ranked):
    """Lấy ứng viên bằng index chất lượng và xếp hạng mô hình trên các cột gọn.

    Đầu vào: connection dict-row; seen: list ASIN train; ranked: list ASIN hoặc None.
    Đầu ra: tối đa 2 × ROW_SIZE item mỗi nhóm; chỉ đọc metadata đầy đủ sau khi chọn ID.
    Top chất lượng đủ cho banner và điền hàng khi mô hình thiếu item; không loại trùng giữa vùng.
    """
    return connection.execute(
        '''WITH ranked AS MATERIALIZED (
          SELECT p.parent_asin, p.catalog_group, r.position
          FROM unnest(%s::text[]) WITH ORDINALITY AS r(asin, position)
          JOIN products p ON p.parent_asin = r.asin
          WHERE p.home_eligible AND p.catalog_group IS NOT NULL
            AND NOT (p.parent_asin = ANY(%s))
        ), personal AS (
          SELECT parent_asin, row_number() OVER (
            PARTITION BY catalog_group ORDER BY position) AS slot FROM ranked
        ), popular AS (
          SELECT top.parent_asin FROM unnest(%s::text[]) AS g(catalog_group)
          CROSS JOIN LATERAL (
            SELECT parent_asin FROM products
            WHERE catalog_group = g.catalog_group AND catalog_group IS NOT NULL
              AND home_eligible AND NOT (parent_asin = ANY(%s))
            ORDER BY quality_score DESC, rating_number DESC, parent_asin
            LIMIT %s
          ) AS top
        ), selected AS (
          SELECT parent_asin FROM personal WHERE slot <= %s
          UNION SELECT parent_asin FROM popular
        ) SELECT p.parent_asin, p.title, p.store, p.main_category, p.average_rating,
                 p.rating_number, p.price, p.images, p.catalog_group, p.quality_score,
                 r.position AS model_position
          FROM selected s JOIN products p USING (parent_asin)
          LEFT JOIN ranked r ON r.parent_asin = p.parent_asin''',
        (ranked or [], seen, list(GROUP_TITLES), seen, ROW_SIZE, ROW_SIZE),
    ).fetchall()
