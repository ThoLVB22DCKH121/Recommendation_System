import json
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

def bundle(directory):
    """Đầu vào: thư mục tạm. Đầu ra: ghi bộ artifact nhỏ có mapping đảo dòng và split riêng."""
    (directory / "config.json").write_text(json.dumps({
        "model_name": "LightGCN", "n_users": 2, "n_items": 4, "embedding_dim": 2,
    }))
    np.save(directory / "user_emb.npy", np.array([[1, 0], [0, 1]], dtype=np.float32))
    np.save(directory / "item_emb.npy", np.array([[10, 0], [3, 1], [3, 2], [1, 3]], dtype=np.float32))
    pq.write_table(pa.table({"user_idx": [1, 0], "user_id": ["other", "known"]}), directory / "user_mapping.parquet")
    pq.write_table(pa.table({"item_idx": [2, 0, 3, 1], "parent_asin": ["C", "A", "D", "B"], "asin": ["child-C", "child-A", "child-D", "child-B"]}), directory / "item_mapping.parquet")
    pq.write_table(pa.table({"user_idx": [1, 0], "item_idx": [3, 0]}), directory / "train_interactions.parquet")
    # Deliberately invalid held-out files: serving must never read either split.
    (directory / "test_interactions.parquet").write_text("do not read")
    (directory / "val_interactions.parquet").write_text("do not read")


@pytest.fixture
def make_bundle():
    """Đầu vào: không có. Đầu ra: hàm tạo artifact nhỏ trong thư mục tạm cho các test."""
    return bundle
