"""Điều phối mô hình, truy vấn và dựng trang chủ; không chứa SQL hay HTTP."""

from collections import Counter

from backend.app.home import repository
from backend.app.home.sections import choose_groups, build_for_you, build_featured, build_category
from backend.app.recommendations.service import get_model


def home_feed(connection, user_id=None):
    """Ghép các vùng trang chủ độc lập từ cùng snapshot dữ liệu.

    Đầu vào: connection PostgreSQL dict-row; user_id là ID demo hoặc None cho khách.
    Đầu ra: dict featured, sections, reason; chỉ dùng lịch sử train, truyền lỗi mô hình/DB ra router.
    """
    connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
    ranked, seen = None, []
    if user_id:
        model = get_model()
        ranked, seen = model.rank(user_id), model.seen_asins(user_id)
    affinity = Counter(row['catalog_group'] for row in repository.fetch_affinity(connection, seen)
                       if row['catalog_group'])
    rows = repository.fetch_candidates(connection, seen, ranked)
    personal = build_for_you(rows) if ranked is not None else None
    sections = [personal] if personal else []
    groups = {row['catalog_group'] for row in rows}
    for key in choose_groups(affinity, groups, bool(personal)):
        section = build_category(rows, key, ranked is not None and bool(affinity[key]))
        if section:
            sections.append(section)
    return {'featured': build_featured(rows), 'sections': sections,
            'reason': 'known_user' if ranked is not None else 'unknown_user' if user_id else 'guest'}
