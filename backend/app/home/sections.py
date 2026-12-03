"""Các hàm thuần dựng hàng sản phẩm; không truy vấn DB hoặc nạp mô hình."""

from urllib.parse import urlencode

from backend.app.home.constants import ROW_SIZE
from backend.app.products.catalog_groups import GROUP_TITLES
from backend.app.products.schemas import present_product


def build_for_you(rows):
    """Dựng hàng cá nhân theo thứ tự LightGCN, không loại item của các vùng khác.

    Đầu vào: list ứng viên có model_position (None nếu ngoài mô hình).
    Đầu ra: dict hàng tối đa ROW_SIZE item; None nếu không có ứng viên mô hình.
    """
    candidates = sorted((row for row in rows if row['model_position'] is not None),
                        key=lambda row: row['model_position'])
    if not candidates:
        return None
    return {'id': 'for-you', 'title': 'Dành cho bạn', 'kind': 'recommendations',
            'description': 'Dựa trên lịch sử tương tác của hồ sơ demo.', 'href': '/recommendations',
            'items': [present_product(row) for row in candidates[:ROW_SIZE]]}


def build_category(rows, key):
    """Dựng một hàng danh mục, theo thứ tự mô hình.

    Đầu vào: list ứng viên; key là mã nhóm.
    Đầu ra: dict hàng tối đa ROW_SIZE item và liên kết bộ lọc; None nếu nhóm rỗng.
    """
    candidates = sorted((row for row in rows if row['catalog_group'] == key
                         and row['model_position'] is not None),
                        key=lambda row: row['model_position'])
    if not candidates:
        return None
    return {'id': key, 'title': GROUP_TITLES[key], 'kind': 'category',
            'description': 'Theo thứ tự đề xuất của mô hình.',
            'href': '/explore?' + urlencode({'group': key}),
            'items': [present_product(row) for row in candidates[:ROW_SIZE]]}
