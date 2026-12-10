"""Kiểm chứng checkpoint, ngữ cảnh và API SASRecText; không huấn luyện."""

import json
import numpy as np
import pytest
import torch
from fastapi.testclient import TestClient
from recommender import main, service
from recommender.config import get_settings
from recommender.sasrectext import SASRecTextRanker
from recommender.sasrectext_pipeline import MODEL_DEFAULTS, PIPELINE_VERSION, Recommender, SASRecText, sha256_file


def portable_bundle(model, cfg, catalog, dataset_fingerprint, example, epoch, best_score, feature_info):
    return {'format_version': 1, 'pipeline_version': PIPELINE_VERSION,
            'model_config': dict(model.cfg), 'training_config': dict(cfg),
            'state_dict': {k: v.detach().cpu().clone() for k, v in model.state_dict().items()},
            'item_tokens': catalog['item_tokens'], 'catalog': catalog['catalog'],
            'dataset_fingerprint': dataset_fingerprint, 'demo_example': example,
            'epoch': int(epoch), 'best_valid_ndcg@10': float(best_score), 'feature_info': dict(feature_info)}


@pytest.fixture
def sas_bundle(tmp_path):
    """Đầu vào: thư mục tạm. Đầu ra: checkpoint thật với E (25,768), 24 ASIN và hai lịch sử nhỏ."""
    torch.set_num_threads(1)
    torch.manual_seed(2024)
    tokens = ['[PAD]'] + [f'B{i:09d}' for i in range(1, 25)]
    features = np.random.default_rng(2024).normal(size=(25, 768)).astype(np.float32)
    features[0] = 0
    model = SASRecText(MODEL_DEFAULTS, features)
    catalog = {'item_tokens': tokens,
               'catalog': [{'parent_asin': item, 'title': item, 'categories': '', 'url': ''} for item in tokens]}
    cfg = {'learning_rate': 0.0001, 'topk': [10, 20], 'exclude_history': False, 'seed': 2024}
    bundle = portable_bundle(model, cfg, catalog, 'fixture', {}, 38, 0.0, {'encoder_name': 'offline-fixture'})
    torch.save(bundle, tmp_path / 'best.pt')
    manifest = {'format_version': 1, 'source_split': 'train',
                'checkpoint_sha256': sha256_file(tmp_path / 'best.pt'),
                'users': {'known': [2, 1], 'other': [3]}}
    (tmp_path / 'histories.json').write_text(json.dumps(manifest), encoding='utf-8')
    return tmp_path


def test_web_ranking_matches_portable_demo_at_10_and_20(sas_bundle):
    """Đầu vào: cùng checkpoint/lịch sử. Đầu ra: thứ tự Top-10/20 bằng demo gốc, E giữ nguyên và PAD bị loại."""
    ranker = SASRecTextRanker(sas_bundle)
    original = Recommender(sas_bundle / 'best.pt', device='cpu')
    before = ranker.recommender.model.plm_embedding.weight.clone()
    ranked = ranker.rank('known')
    for k in [10, 20]:
        expected = original.recommend(['B000000002', 'B000000001'], k=k)
        assert ranked[:k] == [row['parent_asin'] for row in expected]
    assert len(ranked) == 24 and len(set(ranked)) == 24 and '[PAD]' not in ranked
    assert torch.equal(before, ranker.recommender.model.plm_embedding.weight)
    assert ranker.rank('unknown') is None


def test_stable_ties_keep_history_candidates(sas_bundle):
    """Đầu vào: mọi điểm bằng nhau. Đầu ra: hòa theo ID tăng dần, vẫn giữ sản phẩm lịch sử."""
    ranker = SASRecTextRanker(sas_bundle)
    with torch.no_grad():
        for parameter in ranker.recommender.model.parameters():
            if parameter.requires_grad:
                parameter.zero_()
        ranker.recommender.candidates = ranker.recommender.model.candidate_vectors()
    assert ranker.rank('known') == ranker.recommender.tokens[1:]


@pytest.mark.parametrize('corruption', ['checkpoint_hash', 'split', 'padding_id', 'out_of_range', 'empty', 'boolean_id'])
def test_reject_mismatched_or_invalid_histories(sas_bundle, corruption):
    """Đầu vào: lịch sử sai checkpoint/split/ID. Đầu ra: từ chối thay vì ghép nhầm vector."""
    path = sas_bundle / 'histories.json'
    manifest = json.loads(path.read_text())
    if corruption == 'checkpoint_hash':
        manifest['checkpoint_sha256'] = '0' * 64
    elif corruption == 'split':
        manifest['source_split'] = 'test'
    else:
        manifest['users']['known'] = {'padding_id': [0], 'out_of_range': [25], 'empty': [], 'boolean_id': [True]}[corruption]
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        SASRecTextRanker(sas_bundle)


def test_histories_change_cache_namespace(sas_bundle):
    """Đầu vào: cùng trọng số nhưng khác ngữ cảnh. Đầu ra: key cache phiên bản khác."""
    first = SASRecTextRanker(sas_bundle).cache_version
    path = sas_bundle / 'histories.json'
    manifest = json.loads(path.read_text())
    manifest['users']['known'] = [1]
    path.write_text(json.dumps(manifest))
    assert SASRecTextRanker(sas_bundle).cache_version != first


def test_sasrectext_http_profiles_ranking_and_missing_bundle(sas_bundle, monkeypatch, tmp_path):
    """Đầu vào: service chọn SASRecText. Đầu ra: hồ sơ từ train, API đúng model/thứ tự và bundle thiếu báo lỗi."""
    monkeypatch.setenv('RECOMMENDATION_MODEL', 'sasrectext')
    monkeypatch.setenv('SASRECTEXT_HISTORY_SCOPE', 'train')
    monkeypatch.setenv('RECOMMENDATION_ARTIFACTS', str(sas_bundle))
    monkeypatch.setenv('REDIS_URL', '')
    get_settings.cache_clear()
    service._load_model.cache_clear()
    try:
        with TestClient(main.app) as client:
            assert client.get('/v1/users').json()['users'] == ['known', 'other']
            result = client.get('/v1/ranking?user_id=known').json()
            assert result['strategy'] == 'sasrectext'
            assert result['parent_asins'] == service.get_model().rank('known')
            assert client.get('/v1/ranking?user_id=missing').json()['parent_asins'] is None
        with pytest.raises(service.ModelUnavailable):
            service._load_model(tmp_path / 'missing', 'sasrectext')
    finally:
        get_settings.cache_clear()
        service._load_model.cache_clear()


def test_display_history_exceeds_50_while_context_uses_last_50_eligible_items(sas_bundle):
    """Đầu vào: 63 tương tác gồm ASIN không có trong mô hình. Đầu ra: hiển thị đủ 63, suy luận chỉ lấy 50 ASIN hợp lệ cuối."""
    full = ['B000000001'] * 55 + ['UNKNOWN'] + ['B000000002'] * 7
    observed = {'format_version': 1, 'scope': 'all_observed',
                'checkpoint_sha256': sha256_file(sas_bundle / 'best.pt'),
                'source_sha256': {'train': 'fixture', 'valid': 'fixture', 'test': 'fixture'},
                'users': {'known': full, 'other': ['B000000003']}}
    (sas_bundle / 'observed_histories.json').write_text(json.dumps(observed))
    model = SASRecTextRanker(sas_bundle, history_scope='all_observed')
    eligible = [item for item in full if item != 'UNKNOWN']
    assert model.history_parent_asins('known') == full
    assert len(model.history_parent_asins('known')) == 63
    assert model.context_parent_asins('known') == eligible[-50:]
    assert model.rank('known')[:20] == [row['parent_asin'] for row in model.recommender.recommend(eligible, k=20)]
