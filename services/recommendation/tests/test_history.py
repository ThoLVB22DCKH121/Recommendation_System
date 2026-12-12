"""Kiểm tra lịch sử train dùng đúng mapping và độc lập với suy luận."""

from unittest.mock import Mock

import pyarrow as pa
import pyarrow.parquet as pq

from recommender import service


def test_history_uses_lightgcn_train_and_mapping_without_ranking(tmp_path, make_bundle, monkeypatch):
    """Đầu vào: dòng train xen kẽ, mapping đảo dòng; đầu ra: đúng parent_asin, không tính điểm."""
    make_bundle(tmp_path)
    pq.write_table(pa.table({'user_idx': [1, 0, 0, 1, 0], 'item_idx': [1, 2, 0, 3, 1]}),
                   tmp_path / 'train_interactions.parquet')
    # Fixture có validation/test không đọc được; lịch sử phải chỉ dùng train.
    model = service.LightGCN(tmp_path)
    model.rank = Mock(side_effect=AssertionError('History must not run ranking'))
    loader = Mock(return_value=model)
    monkeypatch.setattr(service, 'get_model', loader)
    assert service.get_user_history('known') == ['C', 'A', 'B']
    assert service.get_user_history('other') == ['B', 'D']
    assert service.get_user_history('unknown') is None
    assert all(call.args == ('lightgcn',) for call in loader.call_args_list)
    model.rank.assert_not_called()


def test_known_profile_without_train_returns_empty_history(tmp_path, make_bundle):
    """Đầu vào: user hợp lệ không có dòng train; đầu ra: danh sách rỗng, phân biệt hồ sơ lạ."""
    make_bundle(tmp_path)
    pq.write_table(pa.table({'user_idx': [1], 'item_idx': [3]}), tmp_path / 'train_interactions.parquet')
    model = service.LightGCN(tmp_path)
    assert model.history('known') == []
    assert model.history('missing') is None
