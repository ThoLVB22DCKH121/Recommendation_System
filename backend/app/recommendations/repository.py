"""SQL lấy sản phẩm khuyến nghị; không nạp mô hình hoặc dựng HTTP response."""

CARD_COLUMNS = 'parent_asin, title, store, main_category, average_rating, rating_number, price, images'


def fetch_ranked(connection, ranked, limit, offset):
    """Ghép metadata trước khi phân trang để item không có metadata không chiếm chỗ.

    Đầu vào: connection dict-row; ranked là list parent_asin theo mô hình; limit và offset đã kiểm tra.
    Đầu ra: list bản ghi giữ thứ tự ranked; [] nếu không còn item trong catalog.
    """
    return connection.execute(
        'SELECT ' + ', '.join('p.' + column for column in CARD_COLUMNS.split(', ')) +
        ' FROM unnest(%s::text[]) WITH ORDINALITY AS r(parent_asin, position) '
        'JOIN products p ON p.parent_asin = r.parent_asin ORDER BY r.position LIMIT %s OFFSET %s',
        (ranked, limit, offset),
    ).fetchall()
