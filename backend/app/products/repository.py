"""Product queries; return database rows without HTTP or presentation logic."""


def list_products(connection, *, page=1, page_size=24, q=None, category=None):
    """Return (rows, total) from one snapshot; callers supply validated pagination."""
    clauses, params = [], []
    if q and q.strip():
        # Treat SQL LIKE wildcards as literal characters entered by the user.
        term = q.strip().replace("!", "!!").replace("%", "!%").replace("_", "!_")
        clauses.append("title ILIKE %s ESCAPE '!'")
        params.append(f"%{term}%")
    if category and category.strip():
        clauses.append("main_category = %s")
        params.append(category.strip())
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    # Use one snapshot so the count and page agree during concurrent imports.
    connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
    total = connection.execute("SELECT count(*) AS total FROM products" + where,
                               params).fetchone()["total"]
    rows = connection.execute(
        "SELECT parent_asin, title, store, main_category, average_rating, "
        "rating_number, price, images FROM products" + where
        + " ORDER BY rating_number DESC, parent_asin ASC LIMIT %s OFFSET %s",
        [*params, page_size, (page - 1) * page_size],
    ).fetchall()
    return rows, total


def get_product(connection, parent_asin):
    """Return a product row by identifier, or None when absent."""
    return connection.execute("SELECT * FROM products WHERE parent_asin = %s",
                              (parent_asin,)).fetchone()


def list_categories(connection):
    """Return nonempty catalog category names for the frontend filter."""
    rows = connection.execute(
        "SELECT DISTINCT main_category FROM products "
        "WHERE main_category IS NOT NULL AND trim(main_category) <> '' "
        "ORDER BY main_category"
    ).fetchall()
    return [row["main_category"] for row in rows]
