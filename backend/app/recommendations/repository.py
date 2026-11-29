"""SQL lấy sản phẩm khuyến nghị; không nạp mô hình hoặc dựng HTTP response."""

CARD_COLUMNS = 'parent_asin, title, store, main_category, average_rating, rating_number, price, images'


def fetch_popular(connection, limit, offset):
    """Lấy sản phẩm phổ biến theo số lượt đánh giá.

    Đầu vào: connection dict-row; limit số bản ghi cần lấy; offset số bản ghi bỏ qua.
    Đầu ra: list bản ghi Video Games, thứ tự ổn định theo số đánh giá rồi ASIN.
    """
    return connection.execute(
        f"SELECT {CARD_COLUMNS} FROM products WHERE main_category = 'Video Games' "
        'ORDER BY rating_number DESC, parent_asin ASC LIMIT %s OFFSET %s', (limit, offset),
    ).fetchall()


def fetch_ranked(connection, ranked, limit, offset):
    """Ghép metadata trước khi phân trang để item không có metadata không chiếm chỗ.

    Đầu vào: connection dict-row; ranked là list ASIN theo mô hình; limit và offset đã kiểm tra.
    Đầu ra: list bản ghi giữ thứ tự ranked; [] nếu không còn item trong catalog.
    """
    return connection.execute(
        'SELECT ' + ', '.join('p.' + column for column in CARD_COLUMNS.split(', ')) +
        ' FROM unnest(%s::text[]) WITH ORDINALITY AS r(asin, position) '
        'JOIN products p ON p.parent_asin = r.asin ORDER BY r.position LIMIT %s OFFSET %s',
        (ranked, limit, offset),
    ).fetchall()
