"""Kiểm tra cache giữ thứ tự model và không trở thành dependency bắt buộc."""

import json
from unittest.mock import Mock

import numpy as np
import pytest
from redis.exceptions import ConnectionError

from recommender import service


@pytest.fixture
def cached_model(tmp_path, monkeypatch, make_bundle):
    """Đầu vào: thư mục tạm. Đầu ra: model nhỏ và Redis giả; không đọc cache thật."""
    make_bundle(tmp_path)
    model = service.LightGCN(tmp_path)
    model.rank = Mock(wraps=model.rank)
    client = Mock()
    client.get.return_value = None
    monkeypatch.setattr(service, 'get_model', lambda: model)
    monkeypatch.setattr(service, 'get_cache', lambda: client)
    return model, client


def test_miss_then_hit_preserves_order_and_train_exclusion(cached_model):
    """Đầu vào: cache trống rồi có dữ liệu. Đầu ra: đúng thứ tự B/C/D, model chỉ tính một lần."""
    model, client = cached_model
    assert service.get_ranked_products('known') == ['B', 'C', 'D']
    key, payload = client.set.call_args.args
    assert client.set.call_args.kwargs['ex'] == 1800
    assert key.endswith(':known')
    client.get.return_value = payload
    assert service.get_ranked_products('known') == ['B', 'C', 'D']
    model.rank.assert_called_once_with('known')


@pytest.mark.parametrize('operation', ['get', 'set'])
def test_redis_failure_keeps_recommendations(cached_model, operation):
    """Đầu vào: lỗi đọc/ghi Redis. Đầu ra: kết quả model vẫn được trả nguyên vẹn."""
    model, client = cached_model
    getattr(client, operation).side_effect = ConnectionError('offline')
    assert service.get_ranked_products('known') == ['B', 'C', 'D']
    if operation == 'get':
        client.set.assert_not_called()


@pytest.mark.parametrize('payload', ['bad json', '{}', '[1]'])
def test_corrupt_cache_is_replaced(cached_model, payload):
    """Đầu vào: cache sai định dạng JSON/list ID. Đầu ra: tính lại và ghi kết quả đúng."""
    model, client = cached_model
    client.get.return_value = payload
    assert service.get_ranked_products('known') == ['B', 'C', 'D']
    assert json.loads(client.set.call_args.args[1]) == ['B', 'C', 'D']


def test_keys_separate_users_and_unknown_user_skips_cache(cached_model):
    """Đầu vào: hai hồ sơ, khách và ID lạ. Đầu ra: key riêng; khách/ID lạ không đọc cache."""
    model, client = cached_model
    service.get_ranked_products('known')
    first_key = client.get.call_args.args[0]
    service.get_ranked_products('other')
    assert first_key != client.get.call_args.args[0]
    client.reset_mock()
    assert service.get_ranked_products('new') is None
    assert service.get_ranked_products(None) is None
    client.get.assert_not_called()


def test_artifact_change_changes_cache_version(tmp_path, make_bundle):
    """Đầu vào: bộ artifact có embedding thay đổi. Đầu ra: namespace mới sau nạp lại model."""
    make_bundle(tmp_path)
    first = service.LightGCN(tmp_path).cache_version
    np.save(tmp_path / 'user_emb.npy', np.array([[0, 1], [1, 0]], dtype=np.float32))
    assert service.LightGCN(tmp_path).cache_version != first


def test_disabled_cache_uses_model(cached_model, monkeypatch):
    """Đầu vào: cache tắt. Đầu ra: xếp hạng trực tiếp từ model."""
    model, client = cached_model
    monkeypatch.setattr(service, 'get_cache', lambda: None)
    assert service.get_ranked_products('known') == ['B', 'C', 'D']
    client.get.assert_not_called()
