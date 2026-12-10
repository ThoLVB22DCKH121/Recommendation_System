"""Ghép thứ tự và tên mô hình với metadata trong PostgreSQL."""

from backend.app.recommendations.client import get_ranking
from backend.app.recommendations import repository


class UnknownUser(ValueError):
    """Hồ sơ không có trong mapping của mô hình."""


def recommend(connection, user_id, limit, offset=0):
    """Phân trang theo thứ tự model rồi lấy metadata sản phẩm.

    Đầu vào: connection, user_id bắt buộc, limit và offset.
    Đầu ra: trang khuyến nghị; ném UnknownUser nếu model không có hồ sơ.
    """
    ranking = get_ranking(user_id)
    if ranking is None or ranking.parent_asins is None:
        raise UnknownUser(user_id)
    ranked = ranking.parent_asins

    # Danh sách model đã đầy đủ; xác định trang sau trực tiếp bằng số item.
    rows = repository.fetch_ranked(connection, ranked, limit, offset)

    return {"items": rows, "strategy": ranking.strategy,
            "reason": "known_user", "has_more": offset + limit < len(ranked)}
