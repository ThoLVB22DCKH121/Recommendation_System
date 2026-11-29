"""Load a matched artifact bundle once and rank unseen items by dot product."""

import json
from functools import lru_cache
from threading import Lock

import numpy as np
import pyarrow.parquet as pq

from backend.app.core.config import recommendation_artifacts
from backend.app.products.schemas import present_product
from backend.app.recommendations import repository


class ModelUnavailable(RuntimeError):
    """Artifacts are absent, corrupt or incompatible; never return fake scores."""


def _mapping(path, index_column, id_column, size):
    """Đọc ID theo chỉ số embedding, không theo thứ tự hàng Parquet.

    Đầu vào: path: Path Parquet; index_column/id_column: tên cột; size: số hàng embedding.
    Đầu ra: list[str] ID theo chỉ số 0..size-1; ValueError nếu mapping không hợp lệ hoặc trùng ID.
    """
    table = pq.read_table(path, columns=[index_column, id_column])
    indices = table[index_column].to_numpy()
    identifiers = table[id_column].to_pylist()
    if (indices.dtype.kind not in "iu" or len(indices) != size
            or not np.array_equal(np.sort(indices), np.arange(size))
            or any(not isinstance(value, str) or not value or "\0" in value for value in identifiers)
            or len(set(identifiers)) != size):
        raise ValueError(f"Invalid mapping: {path.name}")
    # Parquet row order is not an embedding index; always use the explicit index.
    return [identifiers[i] for i in np.argsort(indices)]


class LightGCN:
    def __init__(self, directory):
        """Nạp và kiểm tra embedding, mapping và lịch sử train.

        Đầu vào: directory: Path artifact; embedding user (U, D), item (I, D); train gồm user_idx/item_idx.
        Đầu ra: Không trả giá trị; khởi tạo ma trận, mapping và lịch sử CSR (seen_items, offsets); báo lỗi dữ liệu không hợp lệ.
        """
        config = json.loads((directory / "config.json").read_text(encoding="utf-8"))
        if config.get("model_name") != "LightGCN":
            raise ValueError("Expected LightGCN artifacts")
        self.users = np.load(directory / "user_emb.npy", mmap_mode="r", allow_pickle=False)
        self.items = np.load(directory / "item_emb.npy", mmap_mode="r", allow_pickle=False)
        for matrix, count in ((self.users, config["n_users"]), (self.items, config["n_items"])):
            if (matrix.shape != (count, config["embedding_dim"]) or count <= 0
                    or config["embedding_dim"] <= 0 or matrix.dtype.kind != "f"
                    or not np.isfinite(matrix).all()):
                raise ValueError("Invalid embedding shape or values")
        users = _mapping(directory / "user_mapping.parquet", "user_idx", "user_id", len(self.users))
        self.user_indices = {user: i for i, user in enumerate(users)}
        self.item_ids = _mapping(directory / "item_mapping.parquet", "item_idx", "parent_asin", len(self.items))
        train = pq.read_table(directory / "train_interactions.parquet", columns=["user_idx", "item_idx"])
        u, i = train["user_idx"].to_numpy(), train["item_idx"].to_numpy()
        if (u.dtype.kind not in "iu" or i.dtype.kind not in "iu"
                or np.any(u < 0) or np.any(u >= len(self.users))
                or np.any(i < 0) or np.any(i >= len(self.items))):
            raise ValueError("Train interactions reference invalid indices")
        self.seen_items = i[np.argsort(u, kind="stable")]
        self.offsets = np.concatenate(([0], np.cumsum(np.bincount(u, minlength=len(self.users)))))

    def rank(self, user_id):
        """Xếp hạng bằng tích vô hướng, không chuẩn hóa cosine; chỉ loại tương tác train.

        Đầu vào: user_id: ID; dùng vector user (D,) và ma trận item (I, D).
        Đầu ra: list[str] ASIN giảm dần theo điểm, hòa theo chỉ số item; [] nếu hết, None nếu ID lạ; ModelUnavailable nếu điểm không hữu hạn.
        """
        user = self.user_indices.get(user_id)
        if user is None:
            return None
        scores = self.items @ self.users[user]
        if not np.isfinite(scores).all():
            raise ModelUnavailable("Non-finite inference scores")
        scores[self.seen_items[self.offsets[user]:self.offsets[user + 1]]] = -np.inf
        # Sorting 25k items also provides deterministic ties and catalog backfill.
        order = np.argsort(-scores, kind="stable")
        return [self.item_ids[index] for index in order if np.isfinite(scores[index])]

    def seen_asins(self, user_id):
        """Đổi lịch sử train thành mã sản phẩm; không đọc validation/test.

        Đầu vào: user_id: ID người dùng.
        Đầu ra: list[str] ASIN không trùng; [] nếu không có người dùng.
        """
        user = self.user_indices.get(user_id)
        if user is None:
            return []
        return list(dict.fromkeys(self.item_ids[i] for i in
                                  self.seen_items[self.offsets[user]:self.offsets[user + 1]]))


_load_lock = Lock()


@lru_cache(maxsize=1)
def _load_model(directory):
    """Nạp và cache bộ artifact gần nhất trong tiến trình.

    Đầu vào: directory: Path thư mục, đồng thời là khóa cache.
    Đầu ra: LightGCN; chuyển lỗi đọc/kiểm tra dữ liệu thành ModelUnavailable.
    """
    try:
        return LightGCN(directory)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ModelUnavailable("Invalid LightGCN bundle") from exc


def get_model():
    """Lấy mô hình dùng chung, tránh nạp trùng khi request đến đồng thời.

    Đầu vào: Không có tham số; đường dẫn lấy từ cấu hình.
    Đầu ra: LightGCN đã cache hoặc mới nạp; ModelUnavailable nếu artifact lỗi.
    """
    with _load_lock:
        return _load_model(recommendation_artifacts())


def recommend(connection, user_id, limit, offset=0):
    """Ghép metadata trước phân trang để item thiếu metadata không chiếm chỗ.

    Đầu vào: connection: PostgreSQL; user_id: ID hoặc None; limit: số thẻ; offset: số kết quả bỏ qua từ 0.
    Đầu ra: Dict items, strategy, reason, has_more; khách/ID lạ xếp theo số đánh giá, ID hợp lệ dùng LightGCN.
    """
    ranked = get_model().rank(user_id) if user_id else None
    if ranked is None:
        rows = repository.fetch_popular(connection, limit + 1, offset)
        strategy, reason = "popular", "unknown_user" if user_id else "guest"
    else:
        rows = repository.fetch_ranked(connection, ranked, limit + 1, offset)
        strategy, reason = "lightgcn", "known_user"
    return {"items": [present_product(row) for row in rows[:limit]], "strategy": strategy,
            "reason": reason, "has_more": len(rows) > limit}
