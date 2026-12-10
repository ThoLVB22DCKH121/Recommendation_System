"""Kiểm tra API SASRecText có thể cùng tồn tại LightGCN/GRU mà không đổi route hoặc cấu hình của chúng."""
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sasrectext_demo import SASRecTextRanker
from sasrectext_demo import api


def configure(sas_bundle, monkeypatch):
    """Đầu vào: checkpoint nhỏ. Đầu ra: chỉ thiết lập biến SASRECTEXT_* cho test, không ghi file .env."""
    monkeypatch.setenv('SASRECTEXT_ARTIFACTS', str(sas_bundle))
    monkeypatch.setenv('SASRECTEXT_HISTORY_SCOPE', 'train')


def test_api_profiles_ranking_topk_and_complete_history(sas_bundle, monkeypatch):
    """Đầu vào: hồ sơ thật trong checkpoint nhỏ. Đầu ra: Top-K khớp adapter, lịch sử đánh số mới nhất 1."""
    configure(sas_bundle, monkeypatch)
    adapter = SASRecTextRanker(sas_bundle)
    with TestClient(api.app) as client:
        assert client.get('/v1/sasrectext/health').json()['strategy'] == 'sasrectext'
        assert client.get('/v1/sasrectext/users').json()['users'] == ['known', 'other']
        ranked = client.get('/v1/sasrectext/ranking?user_id=known').json()
        assert ranked == {'parent_asins': adapter.rank('known'), 'strategy': 'sasrectext'}
        for k in [10, 20]:
            response = client.get(f'/v1/sasrectext/recommendations?user_id=known&k={k}')
            assert response.status_code == 200
            rows = response.json()['items']
            assert [row['parent_asin'] for row in rows] == ranked['parent_asins'][:k]
            assert [row['rank'] for row in rows] == list(range(1, k + 1))
            assert rows == adapter.recommend('known', k=k)
        history = client.get('/v1/sasrectext/history?user_id=known').json()
        assert history['total'] == 2
        assert history['items'] == [{'position': 1, 'parent_asin': 'B000000001'},
                                    {'position': 2, 'parent_asin': 'B000000002'}]
        assert history['context_parent_asins'] == ['B000000002', 'B000000001']
        assert client.get('/v1/sasrectext/recommendations?user_id=missing').status_code == 404
        assert client.get('/v1/sasrectext/history?user_id=missing').status_code == 404
        assert client.get('/v1/sasrectext/ranking?user_id=missing').json()['parent_asins'] is None
        for query in ['user_id=known&k=11', 'user_id=known&k=21', 'user_id=a%20b', 'user_id=']:
            assert client.get('/v1/sasrectext/recommendations?' + query).status_code == 422


def test_sas_namespace_coexists_with_two_other_models_without_modifying_them(sas_bundle, monkeypatch):
    """Đầu vào: app có route LightGCN/GRU và cấu hình riêng. Đầu ra: thêm SAS không che route hay đổi biến của họ."""
    configure(sas_bundle, monkeypatch)
    monkeypatch.setenv('RECOMMENDATION_MODEL', 'lightgcn')
    monkeypatch.setenv('RECOMMENDATION_ARTIFACTS', 'other-model-directory')
    host = FastAPI()

    @host.get('/v1/ranking')
    def other_model(model: str = 'lightgcn'):
        """Đầu vào: tên mô hình khác. Đầu ra: sentinel để kiểm tra SAS không chiếm route chung."""
        return {'strategy': model, 'parent_asins': [model + '-sentinel']}

    host.include_router(api.router)
    with TestClient(host) as client:
        assert client.get('/v1/ranking').json()['parent_asins'] == ['lightgcn-sentinel']
        assert client.get('/v1/ranking?model=gru4rec').json()['parent_asins'] == ['gru4rec-sentinel']
        assert client.get('/v1/sasrectext/ranking?user_id=known').json()['strategy'] == 'sasrectext'
        assert client.get('/v1/ranking').json()['strategy'] == 'lightgcn'
    import os
    assert os.environ['RECOMMENDATION_MODEL'] == 'lightgcn'
    assert os.environ['RECOMMENDATION_ARTIFACTS'] == 'other-model-directory'


def test_missing_bundle_returns_503_without_fallback(tmp_path, monkeypatch):
    """Đầu vào: thiếu checkpoint SAS. Đầu ra: 503 rõ ràng, không trả kết quả của LightGCN/GRU."""
    monkeypatch.setenv('SASRECTEXT_ARTIFACTS', str(tmp_path))
    with TestClient(api.app) as client:
        response = client.get('/v1/sasrectext/recommendations?user_id=known')
        assert response.status_code == 503
        assert response.json() == {'detail': 'SASRecText model unavailable'}


def test_nonfinite_scores_are_rejected_without_fake_results(sas_bundle, monkeypatch):
    """Đầu vào: mô hình phát sinh NaN khi suy luận. Đầu ra: cả hai API báo 503, không xuất danh sách sai."""
    import torch
    adapter = SASRecTextRanker(sas_bundle)
    monkeypatch.setattr(adapter.recommender.model, 'forward',
                        lambda *args: torch.full((1, len(adapter.recommender.tokens)), torch.nan))
    api.app.dependency_overrides[api.get_ranker] = lambda: adapter
    with TestClient(api.app) as client:
        assert client.get('/v1/sasrectext/ranking?user_id=known').status_code == 503
        assert client.get('/v1/sasrectext/recommendations?user_id=known&k=20').status_code == 503
