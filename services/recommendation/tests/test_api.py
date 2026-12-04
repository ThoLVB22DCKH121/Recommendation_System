"""Hợp đồng API riêng của service, dùng artifact nhỏ và không cần PostgreSQL."""

from fastapi.testclient import TestClient

from recommender import main, service
from recommender.config import get_settings


def test_ranking_users_and_readiness(tmp_path, monkeypatch, make_bundle):
    """Đầu vào: bộ model hai user, không Redis. Đầu ra: API đúng thứ tự và nhận biết ID lạ."""
    make_bundle(tmp_path)
    model = service.LightGCN(tmp_path)
    monkeypatch.setattr(main, 'get_model', lambda: model)
    monkeypatch.setattr(service, 'get_model', lambda: model)
    monkeypatch.setenv('REDIS_URL', '')
    get_settings.cache_clear()
    try:
        with TestClient(main.app) as client:
            assert client.get('/health').json() == {'status': 'ok'}
            assert client.get('/v1/ranking', params={'user_id': 'known'}).json() == {'parent_asins': ['B', 'C', 'D']}
            assert client.get('/v1/ranking', params={'user_id': 'new'}).json() == {'parent_asins': None}
            assert client.get('/v1/users').json() == {'users': ['known', 'other'], 'total': 2, 'next_offset': None}
            assert client.get('/v1/users?offset=50').json()['users'] == []
            assert client.get('/v1/users?offset=-1').status_code == 422
            assert client.get('/v1/ranking?user_id=a%20b').status_code == 422
    finally:
        get_settings.cache_clear()
