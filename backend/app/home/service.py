"""Trang chủ chỉ đóng gói kết quả khuyến nghị thành hàng hiển thị."""

from backend.app.home.constants import ROW_SIZE
from backend.app.home.sections import build_for_you
from backend.app.recommendations.service import recommend


def home_feed(connection, user_id=None):
    """Đầu vào: kết nối PostgreSQL và user_id demo tùy chọn.

    Đầu ra: hàng Dành cho bạn từ trang đầu khuyến nghị; giữ nguyên item và thứ tự.
    Khách chưa đăng nhập dùng catalog phía frontend, không gọi mô hình tại đây.
    """
    if not user_id:
        return {'sections': [], 'reason': 'guest'}
    result = recommend(connection, user_id, ROW_SIZE)
    section = build_for_you(result['items'])
    return {'sections': [section] if section else [], 'reason': result['reason']}
