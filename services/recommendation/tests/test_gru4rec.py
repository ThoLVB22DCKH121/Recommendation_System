"""Kiểm tra mapping, history train và full-ranking GRU4Rec-style bằng dữ liệu nhỏ."""
import json

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import torch

from recommender.gru4rec import GRU4RecVideoGames, GRU4RecRecommender


@pytest.fixture
def bundle(tmp_path):
    """Đầu vào: thư mục tạm; đầu ra: checkpoint và các dòng train đảo thứ tự, cùng timestamp."""
    torch.manual_seed(7)
    cfg = dict(n_items=4, embedding_dim=4, hidden_dim=8, dropout=0.3)
    model = GRU4RecVideoGames(**cfg)
    torch.save({'model_config': cfg, 'model_state': model.state_dict()}, tmp_path / 'best_model.pt')
    (tmp_path / 'item_mapping.json').write_text(json.dumps({'Y': 4, 'A': 2, 'Z': 1, 'B': 3}))
    (tmp_path / 'data_config.json').write_text(json.dumps({'max_history': 3}))
    pq.write_table(pa.table({
        'user_id': ['known', 'other', 'known'],
        'history_length_original': [100, 1, 99], 'timestamp': [10, 8, 10],
        'history_ids': [[1, 2, 3], [4], [4, 1, 2]], 'target_id': [4, 1, 3],
    }), tmp_path / 'train.parquet')
    for name in ('valid.parquet', 'test.parquet', 'test_all.parquet'):
        (tmp_path / name).write_text('Serving must not read held-out data')
    return tmp_path


def test_latest_train_history_appends_target_and_keeps_order(bundle):
    """Đầu vào: train có timestamp trùng và prefix dài; đầu ra: lịch sử đúng, gồm target cuối và cắt max_len."""
    model = GRU4RecRecommender(bundle)
    assert model.histories == {'known': [2, 3, 4], 'other': [4, 1]}
    inputs = []
    hook = model.model.sequence_gru.register_forward_pre_hook(lambda module, args: inputs.append(args[0].batch_sizes.tolist()))
    first = model.rank('known')
    assert inputs == [[1, 1, 1]]
    assert model.rank('known') == first
    assert not model.model.training
    assert model.rank('missing') is None
    hook.remove()


def test_no_padding_candidate_keeps_seen_items_and_stable_id_ties(bundle):
    """Đầu vào: toàn bộ điểm bằng nhau; đầu ra: đúng ID 1..N, giữ seen, không PAD hay lệch một chỉ số."""
    model = GRU4RecRecommender(bundle)
    with torch.no_grad():
        for parameter in model.model.parameters():
            parameter.zero_()
    assert model.rank('known') == ['Z', 'A', 'B', 'Y']
    with torch.inference_mode():
        assert model.model.score_all(torch.tensor([[2, 3, 4]]), torch.tensor([3])).shape == (1, 4)


def test_padding_does_not_change_scores(bundle):
    """Đầu vào: cùng history chạy riêng và trong batch có PAD; đầu ra: điểm tương đương."""
    model = GRU4RecRecommender(bundle).model
    with torch.inference_mode():
        batch = model.score_all(torch.tensor([[4, 0, 0], [2, 3, 4]]), torch.tensor([1, 3]))
        solo = model.score_all(torch.tensor([[4]]), torch.tensor([1]))
    torch.testing.assert_close(batch[:1], solo)
