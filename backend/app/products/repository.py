"""Product queries; return database rows without HTTP or presentation logic."""

def list_products(connection, *, page=1, page_size=24, q=None, category=None, group=None):
    """Lấy danh sách sản phẩm có bộ lọc và phân trang.

    Đầu vào: connection: PostgreSQL; page/page_size đã kiểm tra; q tìm tên, category khớp chính xác, group tùy chọn.
    Đầu ra: Tuple (rows, total) trong cùng snapshot; thứ tự ổn định theo parent_asin.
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

    Đầu vào: connection: PostgreSQL; parent_asin: mã sản phẩm.
    Đầu ra: Dict bản ghi hoặc None nếu không tồn tại.
    """
    return connection.execute("SELECT * FROM products WHERE parent_asin = %s",
                              (parent_asin,)).fetchone()


def list_categories(connection):
    """Lấy danh mục thực tế cho bộ lọc giao diện.

    Đầu vào: connection: kết nối PostgreSQL dict-row.
    Đầu ra: list[str] main_category không rỗng, không trùng, sắp tăng dần.
    """
    rows = connection.execute(
        "SELECT DISTINCT main_category FROM products "
        "WHERE main_category IS NOT NULL AND trim(main_category) <> '' "
        "ORDER BY main_category"
    ).fetchall()
    return [row["main_category"] for row in rows]
