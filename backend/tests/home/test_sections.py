"""Kiểm tra trang chủ không biến đổi kết quả recommendations."""

from copy import deepcopy
from backend.app.home.sections import build_for_you


def test_section_preserves_all_items_and_order():
    """Đầu vào: item lặp, khác nhóm, điểm thấp. Đầu ra: không lọc hoặc sắp xếp lại."""
    items = [{'parent_asin': 'B', 'average_rating': 1, 'catalog_group': None},
             {'parent_asin': 'A', 'average_rating': 5, 'catalog_group': 'switch'},
             {'parent_asin': 'B', 'average_rating': 1, 'catalog_group': None}]
    original = deepcopy(items)
    assert build_for_you(items)['items'] == original
    assert items == original
    assert build_for_you([]) is None
