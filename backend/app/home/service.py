"""Điều phối mô hình, truy vấn và dựng trang chủ; không chứa SQL hay HTTP."""

from backend.app.home import repository
from backend.app.home.sections import build_for_you, build_category
from backend.app.recommendations import service as recommendations
from backend.app.products.catalog_groups import GROUP_TITLES


def home_feed(connection, user_id=None):
    """Ghép các vùng trang chủ độc lập từ cùng snapshot dữ liệu.

    Đầu vào: connection PostgreSQL dict-row; user_id là ID demo hoặc None cho khách.
    Đầu ra: dict sections, reason; chỉ dùng lịch sử train, truyền lỗi mô hình/DB ra router.
    """
    if not user_id:
        return {'sections': [], 'reason': 'guest'}
    # Khách đã được trả về ở trên; lấy thứ tự chung từ Redis hoặc model.
    ranked = recommendations.get_ranked_products(user_id)
    if ranked is None:
        return {'sections': [], 'reason': 'unknown_user'}
    # Chỉ mở snapshot database sau khi hoàn tất phần tính khuyến nghị.
    connection.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
    rows = repository.fetch_candidates(connection, ranked)
    # Các hàng dùng cùng tập ứng viên nhưng chọn sản phẩm độc lập.
    personal = build_for_you(rows)
    sections = [personal] if personal else []
    for key in GROUP_TITLES:
        section = build_category(rows, key)
        if section:
            sections.append(section)
    return {'sections': sections, 'reason': 'known_user'}
