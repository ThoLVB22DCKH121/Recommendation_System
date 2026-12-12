"""Ghép thứ tự từ Recommendation Service với catalog trong PostgreSQL."""

from backend.app.recommendations.client import get_ranked_products, get_user_history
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
    rows = repository.fetch_products_in_order(connection, ranked, limit, offset)

    return {"items": rows, "strategy": model,
            "reason": "known_user", "has_more": offset + limit < len(ranked)}


def interaction_history(connection, user_id, limit=10, page=1):
    """Ghép metadata cho lịch sử train LightGCN của hồ sơ.

    Đầu vào: connection, user_id, limit và page; đầu ra: trang sản phẩm và tổng số.
    Ném UnknownUser khi hồ sơ không có trong mapping; giữ nguyên thứ tự train.
    """
    parent_asins = get_user_history(user_id)
    if parent_asins is None:
        raise UnknownUser(user_id)
    rows = repository.fetch_products_in_order(connection, parent_asins, limit, (page - 1) * limit)
    total = len(parent_asins)
    return {"items": rows, "page": page, "page_size": limit,
            "total": total, "total_pages": (total + limit - 1) // limit}
