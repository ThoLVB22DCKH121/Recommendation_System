"""Các hàm thuần dựng banner và hàng sản phẩm; không truy vấn DB hoặc nạp mô hình."""

from urllib.parse import urlencode

from backend.app.home.constants import GAME_GROUPS, ROW_SIZE, FEATURED_SIZE, MAX_SECTIONS
from backend.app.products.catalog_groups import GROUP_TITLES
from backend.app.products.schemas import present_product


def choose_groups(affinity, available, personalized):
    """Chọn nhóm đa dạng, ưu tiên lịch sử train.

    Đầu vào: affinity là Counter theo nhóm, available là tập nhóm có item, personalized có hàng cá nhân.
    Đầu ra: tối đa 4 nhóm khi có hàng cá nhân, ngược lại 5; hòa điểm giữ thứ tự khai báo.
    """
    def preferred(keys):
        """Xếp nhóm theo sở thích. Đầu vào: list mã nhóm. Đầu ra: list giảm dần affinity."""
        return sorted(keys, key=lambda key: -affinity[key])

    preferred_groups = [preferred(['switch', 'playstation', 'xbox', 'pc'])[0], 'controllers',
                        preferred(['headsets', 'keyboard_mouse'])[0], preferred(['vr', 'retro'])[0]]
    ordered = list(dict.fromkeys(preferred_groups + preferred(list(GROUP_TITLES))))
    return [key for key in ordered if key in available][:MAX_SECTIONS - int(personalized)]


def quality(row):
    """Tạo khóa xếp chất lượng ổn định.

    Đầu vào: bản ghi có quality_score, rating_number, parent_asin.
    Đầu ra: tuple (-điểm, -số đánh giá, ASIN) cho sắp xếp tăng dần.
    """
    return (-row['quality_score'], -row['rating_number'], row['parent_asin'])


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


def build_featured(rows):
    """Chọn top game cho banner, không lấy phụ kiện và không ép khác hệ máy.

    Đầu vào: list ứng viên đã phân nhóm và chấm quality_score.
    Đầu ra: list thẻ tối đa FEATURED_SIZE, giảm dần chất lượng; được trùng với các hàng khác.
    """
    candidates = sorted((row for row in rows if row['catalog_group'] in GAME_GROUPS), key=quality)
    return [present_product(row) for row in candidates[:FEATURED_SIZE]]


def build_category(rows, key, interested):
    """Dựng một hàng danh mục, ưu tiên thứ tự mô hình rồi điểm chất lượng.

    Đầu vào: list ứng viên; key là mã nhóm; interested cho biết người dùng từng tương tác nhóm.
    Đầu ra: dict hàng tối đa ROW_SIZE item và liên kết bộ lọc; None nếu nhóm rỗng.
    """
    candidates = sorted((row for row in rows if row['catalog_group'] == key),
                        key=lambda row: (row['model_position'] is None, row['model_position'] or 0, *quality(row)))
    if not candidates:
        return None
    return {'id': key, 'title': GROUP_TITLES[key], 'kind': 'category',
            'description': 'Theo nhóm bạn quan tâm.' if interested else 'Sản phẩm được đánh giá tốt trong danh mục.',
            'href': '/explore?' + urlencode({'group': key}),
            'items': [present_product(row) for row in candidates[:ROW_SIZE]]}
