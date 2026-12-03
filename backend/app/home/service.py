"""Điều phối mô hình, truy vấn và dựng trang chủ; không chứa SQL hay HTTP."""

from backend.app.home import repository
from backend.app.home.sections import build_for_you, build_category
from backend.app.recommendations.service import get_model
from backend.app.products.catalog_groups import GROUP_TITLES


def home_feed(connection, user_id=None):
    """Ghép các vùng trang chủ độc lập từ cùng snapshot dữ liệu.

    Đầu vào: connection PostgreSQL dict-row; user_id là ID demo hoặc None cho khách.
    Đầu ra: dict sections, reason; chỉ dùng lịch sử train, truyền lỗi mô hình/DB ra router.
    """
    if not user_id:
        return {'sections': [], 'reason': 'guest'}
    connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
    ranked, seen = None, []
    if user_id:
        model = get_model()
        ranked, seen = model.rank(user_id), model.seen_parent_asins(user_id)
    rows = repository.fetch_candidates(connection, seen, ranked)
    personal = build_for_you(rows) if ranked is not None else None
    sections = [personal] if personal else []
    for key in GROUP_TITLES:
        section = build_category(rows, key)
        if section:
            sections.append(section)
    return {'sections': sections,
            'reason': 'known_user' if ranked is not None else 'unknown_user' if user_id else 'guest'}
