"""Kiểm tra mapping, điểm số và tách train/validation/test bằng artifact nhỏ."""
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from recommender.service import LightGCN


def test_mapping_train_exclusion_and_stable_ties(tmp_path, make_bundle):
    """Đầu vào: mapping đảo dòng, điểm bằng nhau. Đầu ra: đúng thứ tự, chỉ loại train."""
    make_bundle(tmp_path)
    model = LightGCN(tmp_path)
    assert model.rank('known') == ['B', 'C', 'D']
    assert model.rank('other') == ['C', 'B', 'A']
    assert model.rank('new') is None
    assert model.seen_parent_asins('known') == ['A']


def test_bad_dimensions_values_and_mapping(tmp_path, make_bundle):
    """Đầu vào: sai chiều, NaN hoặc trùng mapping. Đầu ra: từ chối artifact sai."""
    make_bundle(tmp_path)
    for invalid in (np.zeros((4, 3)), np.full((4, 2), np.nan)):
        np.save(tmp_path / 'item_emb.npy', invalid)
        with pytest.raises(ValueError):
            LightGCN(tmp_path)
    make_bundle(tmp_path)
    pq.write_table(pa.table({'item_idx': [0, 0, 2, 3], 'parent_asin': ['A', 'B', 'C', 'D']}), tmp_path / 'item_mapping.parquet')
    with pytest.raises(ValueError):
        LightGCN(tmp_path)


def test_train_out_of_range(tmp_path, make_bundle):
    """Đầu vào: train tham chiếu item ngoài ma trận. Đầu ra: từ chối artifact."""
    make_bundle(tmp_path)
    pq.write_table(pa.table({'user_idx': [0], 'item_idx': [4]}), tmp_path / 'train_interactions.parquet')
    with pytest.raises(ValueError):
        LightGCN(tmp_path)
