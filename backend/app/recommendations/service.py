"""Ghép thứ tự từ Recommendation Service với catalog trong PostgreSQL."""

from backend.app.recommendations.client import get_ranked_products
from backend.app.recommendations import repository
from backend.app.recommendations.schemas import ModelName


class UnknownUser(ValueError):
    """Hồ sơ không có trong mapping của mô hình."""


def recommend(connection, user_id, limit, offset=0, model: ModelName = "lightgcn"):
    """Phân trang theo thứ tự model rồi lấy metadata sản phẩm.

    Đầu vào: connection, user_id bắt buộc, limit và offset và model.
    Đầu ra: trang khuyến nghị; ném UnknownUser nếu model không có hồ sơ.
    """
    ranked = get_ranked_products(user_id, model)
    if ranked is None:
        raise UnknownUser(user_id)

    # Danh sách model đã đầy đủ; xác định trang sau trực tiếp bằng số item.
    rows = repository.fetch_ranked(connection, ranked, limit, offset)

    return {"items": rows, "strategy": model,
            "reason": "known_user", "has_more": offset + limit < len(ranked)}
