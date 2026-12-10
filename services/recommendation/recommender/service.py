"""Nạp artifact một lần, tính điểm LightGCN trực tiếp theo hồ sơ."""

import pickle
from functools import lru_cache
from threading import Lock

import numpy as np
import pyarrow.parquet as pq

from recommender.config import get_settings


class ModelUnavailable(RuntimeError):
    """Artifacts are absent, corrupt or incompatible; never return fake scores."""


def _mapping(path, index_column, id_column):
    """Đọc ID theo chỉ số embedding, không theo thứ tự hàng Parquet.
    """
    table = pq.read_table(path, columns=[index_column, id_column])
    indices = table[index_column].to_numpy()
    identifiers = table[id_column].to_pylist()

    # Thứ tự dòng Parquet có thể khác chỉ số vector; sắp lại theo cột index.
    return [identifiers[i] for i in np.argsort(indices)]


class LightGCN:
    strategy = 'lightgcn'

    def __init__(self, directory):
        """Nạp và kiểm tra embedding, mapping và lịch sử train.
        """
        # Nạp embedding; mmap_mode="r" để tránh copy vào RAM, allow_pickle=False để an toàn.
        self.users = np.load(directory / "user_emb.npy", mmap_mode="r", allow_pickle=False)
        self.items = np.load(directory / "item_emb.npy", mmap_mode="r", allow_pickle=False)


        # Mapping nối ID nghiệp vụ với đúng hàng trong ma trận embedding.
        self.user_ids = _mapping(directory / "user_mapping.parquet", "user_idx", "user_id")
        self.user_indices = {user_id: index for index, user_id in enumerate(self.user_ids)}
        self.parent_asins = _mapping(directory / "item_mapping.parquet", "item_idx", "parent_asin")

        # Chỉ dùng train để loại item đã thấy; validation/test dành cho đánh giá.
        train = pq.read_table(directory / "train_interactions.parquet", columns=["user_idx", "item_idx"])
        u, i = train["user_idx"].to_numpy(), train["item_idx"].to_numpy()

        # Gom item theo user; offsets xác định đoạn lịch sử của từng hồ sơ.
        self.seen_items = i[np.argsort(u, kind="stable")]
        self.offsets = np.concatenate(([0], np.cumsum(np.bincount(u, minlength=len(self.users)))))

    def rank(self, user_id):
        """Xếp hạng bằng tích vô hướng, không chuẩn hóa cosine; chỉ loại tương tác train.
        """
        user = self.user_indices.get(user_id)
        if user is None:
            return None

        # Tích vô hướng tính đồng thời điểm của user với toàn bộ item.
        scores = self.items @ self.users[user]

        scores[self.seen_items[self.offsets[user]:self.offsets[user + 1]]] = -np.inf
        # Giữ thứ tự index khi bằng điểm; giữ đủ danh sách cho các trang tiếp theo.
        order = np.argsort(-scores, kind="stable")
        return [self.parent_asins[index] for index in order if np.isfinite(scores[index])]


_load_lock = Lock()


@lru_cache(maxsize=1)
def _load_model(directory, model_name='lightgcn', history_scope='train'):
    """Nạp và cache bộ artifact gần nhất trong tiến trình.

    Đầu vào: directory: thư mục artifact; model_name: loại mô hình; cả hai tạo khóa cache.
    Đầu ra: mô hình được chọn; chuyển lỗi đọc/kiểm tra dữ liệu thành ModelUnavailable.
    """
    try:
        if model_name == 'sasrectext':
            from recommender.sasrectext import SASRecTextRanker
            return SASRecTextRanker(directory, history_scope=history_scope)
        if model_name != 'lightgcn':
            raise ValueError('Unsupported recommendation model')
        return LightGCN(directory)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, ImportError, EOFError, pickle.UnpicklingError) as exc:
        raise ModelUnavailable('Invalid recommendation bundle') from exc


def get_model():
    """Lấy mô hình dùng chung, tránh nạp trùng khi request đến đồng thời.

    Đầu vào: Không có tham số; đường dẫn lấy từ cấu hình.
    Đầu ra: mô hình đã cache hoặc mới nạp; ModelUnavailable nếu artifact lỗi.
    """
    with _load_lock:
        settings = get_settings()
        return _load_model(settings.recommendation_artifacts, settings.recommendation_model,
                           settings.sasrectext_history_scope)


def get_ranked_products(user_id):
    """Đầu vào: user_id demo. Đầu ra: thứ tự parent_asin tính mới, None nếu khách/ID lạ.

    Giữ model trong bộ nhớ, không lưu kết quả xếp hạng giữa các request.
    """
    if not user_id:
        return None
    return get_model().rank(user_id)
