"""Hợp đồng API riêng của service, dùng artifact nhỏ và không cần PostgreSQL."""

from fastapi.testclient import TestClient

from recommender import main, service
from recommender.config import get_settings


def test_ranking_users_and_readiness(tmp_path, monkeypatch, make_bundle):
    """Đầu vào: bộ model hai user. Đầu ra: API đúng thứ tự và nhận biết ID lạ."""
    make_bundle(tmp_path)
    model = service.LightGCN(tmp_path)
    monkeypatch.setattr(main, 'get_model', lambda model_name="lightgcn": model)
    monkeypatch.setattr(service, 'get_model', lambda model_name="lightgcn": model)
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
            assert client.get('/v1/ranking?user_id=known&model=invalid').status_code == 422
            assert client.get('/v1/ranking?user_id=known&model=sasrectext').json() == {'parent_asins': ['B', 'C', 'D']}
            assert client.get('/v1/history?user_id=known').json() == {'parent_asins': ['A']}
            assert client.get('/v1/history?user_id=other').json() == {'parent_asins': ['D']}
            assert client.get('/v1/history?user_id=new').json() == {'parent_asins': None}
            assert client.get('/v1/history').status_code == 422
            assert client.get('/v1/history?user_id=a%20b').status_code == 422
    finally:
        get_settings.cache_clear()


def test_ranking_dispatches_to_selected_model(monkeypatch):
    """Đầu vào: cùng user với hai model; đầu ra: gọi đúng model và giữ thứ tự khác nhau."""
    from types import SimpleNamespace
    models = {'lightgcn': SimpleNamespace(rank=lambda user: ['A', 'B']),
              'sasrectext': SimpleNamespace(rank=lambda user: ['B', 'A']),
              'gru4rec': SimpleNamespace(rank=lambda user: ['C', 'A'])}
    monkeypatch.setattr(service, 'get_model', lambda model_name='lightgcn': models[model_name])
    monkeypatch.setattr(main, 'get_model', lambda model_name='lightgcn': models[model_name])
    with TestClient(main.app) as client:
        for model_name, expected in [('lightgcn', ['A', 'B']), ('sasrectext', ['B', 'A']), ('gru4rec', ['C', 'A'])]:
            assert client.get('/v1/ranking', params={'user_id': 'known', 'model': model_name}).json()['parent_asins'] == expected
