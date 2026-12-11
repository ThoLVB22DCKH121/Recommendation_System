"""Kiểm tra inference SASRecText bằng checkpoint nhỏ; không đọc artifact thật."""
import json

import pytest
import torch

from recommender.sasrectext import SASRecText, SASRecTextRecommender


@pytest.fixture
def bundle(tmp_path):
    """Đầu vào: thư mục tạm; đầu ra: checkpoint nhỏ và history train theo chỉ số SASRecText."""
    torch.manual_seed(42)
    cfg = dict(max_len=3, text_dim=4, hidden_size=4, inner_size=8, n_layers=1, n_heads=2,
               hidden_dropout=0.5, attention_dropout=0.5, adaptor_dropout=0.2,
               adaptor_hidden=6, layer_norm_eps=1e-12, use_sdpa=True)
    features = torch.randn(5, 4)
    features[0] = 0
    model = SASRecText(cfg, features)
    data = {'model_config': cfg, 'state_dict': model.state_dict(),
            'item_tokens': ['[PAD]', 'A', 'B', 'C', 'D'], 'training_config': {'exclude_history': False}}
    torch.save(data, tmp_path / 'best.pt')
    (tmp_path / 'histories.json').write_text(json.dumps({'users': {'known': [4, 1, 3, 2]}}))
    # Hai tệp này không được dùng để phục vụ history train.
    (tmp_path / 'observed_histories.json').write_text('not JSON')
    (tmp_path / 'test_interactions.parquet').write_text('not parquet')
    return tmp_path, data


def test_full_ranking_padding_history_policy_and_ties(bundle):
    """Đầu vào: điểm bằng nhau; đầu ra: bỏ PAD, giữ history, đủ ứng viên, tie theo item index."""
    directory, data = bundle
    model = SASRecTextRecommender(directory)
    with torch.inference_mode():
        model.candidates.zero_()
    assert model.rank('known') == ['A', 'B', 'C', 'D']
    assert model.rank('unknown') is None
    data['training_config']['exclude_history'] = True
    torch.save(data, directory / 'best.pt')
    excluded = SASRecTextRecommender(directory)
    with torch.inference_mode():
        excluded.candidates.zero_()
    assert excluded.rank('known') == ['D']  # Chỉ loại prefix đã cắt còn [1,3,2], đúng notebook.


def test_sequence_order_and_last_window_are_preserved(bundle):
    """Đầu vào: lịch sử dài hơn max_len; đầu ra: giữ ba tương tác cuối theo thứ tự thời gian."""
    directory, _ = bundle
    model = SASRecTextRecommender(directory)
    inputs = []
    hook = model.model.register_forward_pre_hook(lambda module, args: inputs.append(args[0].tolist()))
    first = model.rank('known')
    assert inputs == [[[1, 3, 2]]]
    assert model.rank('known') == first  # Dropout phải tắt khi phục vụ.
    assert len(first) == 4 and set(first) == {'A', 'B', 'C', 'D'}
    assert not model.model.training
    assert model.candidates.shape == (5, 4)
    hook.remove()
