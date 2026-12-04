"""Ghép thứ tự từ Recommendation Service với catalog trong PostgreSQL."""

from backend.app.recommendations.client import ModelUnavailable, get_ranked_products
from backend.app.products.schemas import present_product
from backend.app.recommendations import repository


def recommend(connection, user_id, limit, offset=0):
    """Phân trang theo thứ tự model rồi lấy metadata sản phẩm.

    Đầu vào: connection: PostgreSQL; user_id: ID hoặc None; limit: số thẻ; offset: số kết quả bỏ qua từ 0.
    Đầu ra: Dict items, strategy, reason, has_more; khách/ID lạ trả rỗng, ID hợp lệ dùng LightGCN.
    """
    ranked = get_ranked_products(user_id)
    if ranked is None:
        return {"items": [], "strategy": None, "reason": "unknown_user" if user_id else "guest", "has_more": False}
    # Danh sách model đã đầy đủ; xác định trang sau trực tiếp bằng số item.
    rows = repository.fetch_ranked(connection, ranked, limit, offset)
    return {"items": [present_product(row) for row in rows], "strategy": "lightgcn",
            "reason": "known_user", "has_more": offset + limit < len(ranked)}
