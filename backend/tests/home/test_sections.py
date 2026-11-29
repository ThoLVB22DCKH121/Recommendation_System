"""Kiểm thử logic chọn hàng bằng dữ liệu nhỏ, không cần PostgreSQL."""

from collections import Counter
from copy import deepcopy

from backend.app.home.sections import build_category, build_featured, build_for_you, choose_groups


def candidate(asin, group='switch', score=4.5, position=None):
    """Tạo ứng viên kiểm thử. Đầu vào: ID, nhóm, điểm và hạng mô hình. Đầu ra: dict metadata tối thiểu."""
    return {'parent_asin': asin, 'title': asin, 'images': [], 'catalog_group': group,
            'quality_score': score, 'rating_number': 100, 'model_position': position}


def test_banner_only_games_quality_order_and_limit():
    """Đầu vào: game và phụ kiện có điểm cao hơn. Đầu ra: banner chỉ giữ top 3 game theo chất lượng."""
    rows = [candidate('controller', 'controllers', 5), candidate('vr', 'vr', 5),
            *[candidate(str(i), score=4 + i / 10, position=10-i) for i in range(5)]]
    assert [p['parent_asin'] for p in build_featured(rows)] == ['4', '3', '2']


def test_sections_are_independent_and_do_not_mutate_input():
    """Đầu vào: game phù hợp cả ba vùng. Đầu ra: mỗi vùng giữ game, dữ liệu đầu vào không đổi."""
    rows = [candidate('A', position=1)]
    original = deepcopy(rows)
    assert build_featured(rows)[0]['parent_asin'] == 'A'
    assert build_for_you(rows)['items'][0]['parent_asin'] == 'A'
    assert build_category(rows, 'switch', True)['items'][0]['parent_asin'] == 'A'
    assert rows == original


def test_model_ranking_precedes_quality_and_backfills_category():
    """Đầu vào: item theo mô hình và item ngoài mô hình. Đầu ra: cá nhân chỉ dùng mô hình, danh mục thêm item chất lượng."""
    rows = [candidate('outside', score=5), candidate('second', position=2), candidate('first', position=1)]
    assert [p['parent_asin'] for p in build_for_you(rows)['items']] == ['first', 'second']
    assert [p['parent_asin'] for p in build_category(rows, 'switch', False)['items']] == ['first', 'second', 'outside']
    assert build_category(rows, 'pc', False) is None
    assert build_for_you([]) is None
    assert build_featured([]) == []


def test_affinity_and_row_limits():
    """Đầu vào: lịch sử theo nhóm và hơn 8 item. Đầu ra: bốn nhóm phù hợp, mỗi hàng tối đa 8 item."""
    groups = {'switch', 'pc', 'controllers', 'keyboard_mouse', 'retro'}
    assert choose_groups(Counter(pc=4, keyboard_mouse=3, retro=2), groups, True) == [
        'pc', 'controllers', 'keyboard_mouse', 'retro']
    rows = [candidate(str(i), position=i+1) for i in range(12)]
    assert len(build_for_you(rows)['items']) == 8
    assert len(build_category(rows, 'switch', False)['items']) == 8
