"""Kiểm tra cách xếp hạng và tính đồng bộ của bộ LightGCN trước khi triển khai."""
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from recommender.service import LightGCN

ARTIFACTS = Path(__file__).resolve().parents[3] / 'ml/artifacts/lightgcn'


def test_mapping_train_exclusion_and_stable_ties(tmp_path, make_bundle):
    """Đầu vào: mapping đảo dòng, điểm bằng nhau. Đầu ra: đúng thứ tự, chỉ loại train."""
    make_bundle(tmp_path)
    model = LightGCN(tmp_path)
    assert model.rank('known') == ['B', 'C', 'D']
    assert model.rank('other') == ['C', 'B', 'A']
    assert model.rank('new') is None


def test_deployed_embeddings_match_mappings():
    """Đầu vào là hai ma trận (U, D), (I, D) và mapping. Báo lỗi nếu sai chiều, giá trị hay ID."""
    users = np.load(ARTIFACTS / 'user_emb.npy', mmap_mode='r')
    items = np.load(ARTIFACTS / 'item_emb.npy', mmap_mode='r')
    assert users.ndim == items.ndim == 2
    assert users.shape[1] == items.shape[1] > 0
    for kind, vectors, id_column in [('user', users, 'user_id'), ('item', items, 'parent_asin')]:
        assert np.isfinite(vectors).all()
        mapping = pq.read_table(ARTIFACTS / f'{kind}_mapping.parquet')
        indices = mapping[f'{kind}_idx'].to_numpy()
        np.testing.assert_array_equal(np.sort(indices), np.arange(len(vectors)))
        ids = mapping[id_column].to_pylist()
        assert all(ids) and len(set(ids)) == len(vectors)


def test_deployed_train_indices_in_range():
    """Nhận các chỉ số train và báo lỗi nếu có tương tác nằm ngoài ma trận embedding."""
    train = pq.read_table(ARTIFACTS / 'train_interactions.parquet', columns=['user_idx', 'item_idx'])
    for kind in ('user', 'item'):
        count = len(np.load(ARTIFACTS / f'{kind}_emb.npy', mmap_mode='r'))
        indices = train[f'{kind}_idx'].to_numpy()
        assert 0 <= indices.min() <= indices.max() < count
