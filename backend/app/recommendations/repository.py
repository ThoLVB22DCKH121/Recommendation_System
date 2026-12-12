"""SQL ghép metadata cho khuyến nghị và lịch sử theo thứ tự ID đầu vào."""

CARD_COLUMNS = 'parent_asin, title, store, main_category, average_rating, rating_number, price, images'


def fetch_products_in_order(connection, parent_asins, limit, offset):
    """Lấy một trang sản phẩm, giữ nguyên thứ tự danh sách ID.

    Đầu vào: connection, parent_asins, limit và offset; đầu ra: các dòng metadata.
    """
    # Cắt trang trước truy vấn; WITH ORDINALITY giữ đúng thứ tự ID trong trang.
    return connection.execute(
        'SELECT ' + ', '.join('p.' + column for column in CARD_COLUMNS.split(', ')) +
        ' FROM unnest(%s::text[]) WITH ORDINALITY AS r(parent_asin, position) '
        'JOIN products p ON p.parent_asin = r.parent_asin ORDER BY r.position',
        (parent_asins[offset:offset + limit],),
    ).fetchall()
