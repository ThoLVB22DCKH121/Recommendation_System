"""Product queries; return database rows without HTTP or presentation logic."""

def list_products(connection, *, page=1, page_size=24, q=None, category=None, group=None):
    """Lấy danh sách sản phẩm có bộ lọc và phân trang.
    """
    clauses, params = [], []
    if q and q.strip():
        # Escape ký tự LIKE để % và _ trong từ khóa được tìm như văn bản thường.
        term = q.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_")
        clauses.append("title ILIKE %s ESCAPE '!'")
        params.append(f"%{term}%")
    if category and category.strip():
        clauses.append("main_category = %s")
        params.append(category.strip())
    if group:
        clauses.append('catalog_group = %s')
        params.append(group.value)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    # Tổng số và trang dữ liệu dùng cùng snapshot, tránh lệch khi đang import.
    connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    total = connection.execute("SELECT count(*) AS total FROM products" + where,
                               params).fetchone()["total"]
    rows = connection.execute(
        "SELECT parent_asin, title, store, main_category, average_rating, "
        "rating_number, price, images FROM products" + where
        + " ORDER BY parent_asin ASC LIMIT %s OFFSET %s",
        [*params, page_size, (page - 1) * page_size],
    ).fetchall()
    return rows, total


def get_product(connection, parent_asin):
    """Tra cứu chi tiết sản phẩm theo mã Amazon.
    """
    return connection.execute("SELECT * FROM products WHERE parent_asin = %s",
                              (parent_asin,)).fetchone()


def list_reviews(connection, parent_asin, *, page=1, page_size=5, rating=None):
    """Lấy review của sản phẩm, mới nhất trước; dùng review_id để ổn định khi trùng ngày.

    Đầu vào: kết nối PostgreSQL, parent_asin, phân trang và rating tùy chọn (1..5).
    Đầu ra: (rows, total) trong cùng snapshot; không ghi dữ liệu.
    """
    connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    where = " WHERE parent_asin = %s"
    params = [parent_asin]
    if rating is not None:
        where += " AND rating = %s"
        params.append(rating)
    total = connection.execute("SELECT count(*) AS total FROM reviews" + where, params).fetchone()["total"]
    rows = connection.execute(
        "SELECT review_id, user_id, rating, title, text, reviewed_at, helpful_vote, verified_purchase "
        "FROM reviews" + where + " ORDER BY reviewed_at DESC, review_id DESC LIMIT %s OFFSET %s",
        [*params, page_size, (page - 1) * page_size],
    ).fetchall()
    return rows, total
