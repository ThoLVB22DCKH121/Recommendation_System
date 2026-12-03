"""Kiểm thử logic chọn hàng bằng dữ liệu nhỏ, không cần PostgreSQL."""

from copy import deepcopy

from backend.app.home.sections import build_category, build_for_you


def candidate(parent_asin, group='switch', score=4.5, position=None):
    """Tạo ứng viên kiểm thử. Đầu vào: ID, nhóm, điểm và hạng mô hình. Đầu ra: dict metadata tối thiểu."""
    return {'parent_asin': parent_asin, 'title': parent_asin, 'images': [], 'catalog_group': group,
            'average_rating': score, 'rating_number': 100, 'model_position': position}


def test_sections_are_independent_and_do_not_mutate_input():
    """Đầu vào: game phù hợp cả hai hàng. Đầu ra: mỗi vùng giữ game, dữ liệu đầu vào không đổi."""
    rows = [candidate('A', position=1)]
    original = deepcopy(rows)
    assert build_for_you(rows)['items'][0]['parent_asin'] == 'A'
    assert build_category(rows, 'switch')['items'][0]['parent_asin'] == 'A'
    assert rows == original


def test_model_order_ignores_quality_and_excludes_outside_items():
    """Đầu vào: item theo mô hình và item ngoài mô hình. Đầu ra: cá nhân và danh mục chỉ giữ thứ tự mô hình."""
    rows = [candidate('outside', score=5), candidate('second', score=5, position=2), candidate('first', score=2, position=1)]
    assert [p['parent_asin'] for p in build_for_you(rows)['items']] == ['first', 'second']
    assert [p['parent_asin'] for p in build_category(rows, 'switch')['items']] == ['first', 'second']
    assert build_category(rows, 'pc') is None
    assert build_for_you([]) is None


def test_row_limits():
    """Đầu vào: hơn 8 item. Đầu ra: mỗi hàng tối đa 8 item."""
    rows = [candidate(str(i), position=i+1) for i in range(12)]
    assert len(build_for_you(rows)['items']) == 8
    assert len(build_category(rows, 'switch')['items']) == 8
