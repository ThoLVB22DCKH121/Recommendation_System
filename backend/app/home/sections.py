"""Đóng gói nội dung trang chủ; không lọc, sắp xếp hay truy vấn sản phẩm."""


def build_for_you(items):
    """Đầu vào: các thẻ sản phẩm đã phân trang từ recommendations.

    Đầu ra: hàng Dành cho bạn giữ nguyên danh sách; None nếu danh sách rỗng.
    """
    if not items:
        return None
    return {'id': 'for-you', 'title': 'Dành cho bạn', 'kind': 'recommendations',
            'description': 'Dựa trên lịch sử tương tác của hồ sơ demo.',
            'href': '/recommendations', 'items': items}
