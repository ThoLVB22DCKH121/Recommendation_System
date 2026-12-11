"""Kiểm tra mỗi request tính lại thứ tự bằng model đã nạp."""
from unittest.mock import Mock
from recommender import service


def test_each_request_recomputes_ranking(tmp_path, monkeypatch, make_bundle):
    """Đầu vào: gọi hai lần cùng user. Đầu ra: hai lần rank, giữ đúng thứ tự và loại train."""
    make_bundle(tmp_path)
    model = service.LightGCN(tmp_path)
    model.rank = Mock(wraps=model.rank)
    monkeypatch.setattr(service, 'get_model', lambda model_name="lightgcn": model)
    assert service.get_ranked_products('known') == ['B', 'C', 'D']
    assert service.get_ranked_products('known') == ['B', 'C', 'D']
    assert model.rank.call_count == 2
