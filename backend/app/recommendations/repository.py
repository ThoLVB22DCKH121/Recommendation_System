"""SQL lấy sản phẩm khuyến nghị; không nạp mô hình hoặc dựng HTTP response."""

CARD_COLUMNS = 'parent_asin, title, store, main_category, average_rating, rating_number, price, images'


def fetch_ranked(connection, ranked, limit, offset):
    """Lấy metadata cho một trang đã cắt theo thứ tự mô hình.

    Đầu vào: connection dict-row; ranked là list parent_asin theo mô hình; limit và offset đã kiểm tra.
    Đầu ra: list bản ghi của trang, giữ thứ tự ranked; mọi item mô hình có metadata.
    """
    # Cắt trang trước truy vấn; WITH ORDINALITY giữ đúng thứ tự model trong trang.
    return connection.execute(
        'SELECT ' + ', '.join('p.' + column for column in CARD_COLUMNS.split(', ')) +
        ' FROM unnest(%s::text[]) WITH ORDINALITY AS r(parent_asin, position) '
        'JOIN products p ON p.parent_asin = r.parent_asin ORDER BY r.position',
        (ranked[offset:offset + limit],),
    ).fetchall()
