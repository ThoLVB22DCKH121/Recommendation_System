"""Nạp artifact một lần, tính điểm LightGCN và cache thứ tự sản phẩm theo hồ sơ."""

import json
import hashlib
import logging
from functools import lru_cache
from threading import Lock

import numpy as np
import pyarrow.parquet as pq
from redis.exceptions import RedisError

from recommender.config import get_settings
from recommender.cache import get_cache

logger = logging.getLogger(__name__)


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
    # Thứ tự dòng Parquet có thể khác chỉ số vector; sắp lại theo cột index.
    return [identifiers[i] for i in np.argsort(indices)]


class LightGCN:
    def __init__(self, directory):
        """Nạp và kiểm tra embedding, mapping và lịch sử train.

        Đầu vào: directory: Path artifact; embedding user (U, D), item (I, D); train gồm user_idx/item_idx.
        Đầu ra: Không trả giá trị; khởi tạo ma trận, mapping và lịch sử CSR (seen_items, offsets); báo lỗi dữ liệu không hợp lệ.
        """
        # Đọc trực tiếp artifact; lỗi thiếu/hỏng file được chuyển thành 503 ở tầng API.
        config = json.loads((directory / "config.json").read_text(encoding="utf-8"))
        if config.get("model_name") != "LightGCN":
            raise ValueError("Expected LightGCN artifacts")
        self.users = np.load(directory / "user_emb.npy", mmap_mode="r", allow_pickle=False)
        self.items = np.load(directory / "item_emb.npy", mmap_mode="r", allow_pickle=False)
        # Kiểm tra một lần khi nạp để không ghép nhầm kích thước embedding.
        for matrix, count in ((self.users, config["n_users"]), (self.items, config["n_items"])):
            if (matrix.shape != (count, config["embedding_dim"]) or count <= 0
                    or config["embedding_dim"] <= 0 or matrix.dtype.kind != "f"
                    or not np.isfinite(matrix).all()):
                raise ValueError("Invalid embedding shape or values")
        # Mapping nối ID nghiệp vụ với đúng hàng trong ma trận embedding.
        users = _mapping(directory / "user_mapping.parquet", "user_idx", "user_id", len(self.users))
        self.user_indices = {user: i for i, user in enumerate(users)}
        self.parent_asins = _mapping(directory / "item_mapping.parquet", "item_idx", "parent_asin", len(self.items))
        # Chỉ dùng train để loại item đã thấy; validation/test dành cho đánh giá.
        train = pq.read_table(directory / "train_interactions.parquet", columns=["user_idx", "item_idx"])
        u, i = train["user_idx"].to_numpy(), train["item_idx"].to_numpy()
        if (u.dtype.kind not in "iu" or i.dtype.kind not in "iu"
                or np.any(u < 0) or np.any(u >= len(self.users))
                or np.any(i < 0) or np.any(i >= len(self.items))):
            raise ValueError("Train interactions reference invalid indices")
        # Gom item theo user; offsets xác định đoạn lịch sử của từng hồ sơ.
        self.seen_items = i[np.argsort(u, kind="stable")]
        self.offsets = np.concatenate(([0], np.cumsum(np.bincount(u, minlength=len(self.users)))))
        # Hash là phiên bản cache, không phải kiểm tra tồn tại file; chỉ tính lúc nạp.
        digest = hashlib.sha256()
        for name in ('config.json', 'user_emb.npy', 'item_emb.npy', 'user_mapping.parquet',
                     'item_mapping.parquet', 'train_interactions.parquet'):
            with (directory / name).open('rb') as stream:
                digest.update(hashlib.file_digest(stream, 'sha256').digest())
        self.cache_version = digest.hexdigest()

    def rank(self, user_id):
        """Xếp hạng bằng tích vô hướng, không chuẩn hóa cosine; chỉ loại tương tác train.

        Đầu vào: user_id: ID; dùng vector user (D,) và ma trận item (I, D).
        Đầu ra: list[str] parent_asin giảm dần theo điểm, hòa theo chỉ số item; [] nếu hết, None nếu ID lạ; ModelUnavailable nếu điểm không hữu hạn.
        """
        user = self.user_indices.get(user_id)
        if user is None:
            return None
        # Tích vô hướng tính đồng thời điểm của user với toàn bộ item.
        scores = self.items @ self.users[user]
        if not np.isfinite(scores).all():
            raise ModelUnavailable("Non-finite inference scores")
        scores[self.seen_items[self.offsets[user]:self.offsets[user + 1]]] = -np.inf
        # Giữ thứ tự index khi bằng điểm; giữ đủ danh sách cho các trang tiếp theo.
        order = np.argsort(-scores, kind="stable")
        return [self.parent_asins[index] for index in order if np.isfinite(scores[index])]

    def seen_parent_asins(self, user_id):
        """Đổi lịch sử train thành mã sản phẩm; không đọc validation/test.

        Đầu vào: user_id: ID người dùng.
        Đầu ra: list[str] parent_asin không trùng; [] nếu không có người dùng.
        """
        user = self.user_indices.get(user_id)
        if user is None:
            return []
        return list(dict.fromkeys(self.parent_asins[i] for i in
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
        return _load_model(get_settings().recommendation_artifacts)


def get_ranked_products(user_id):
    """Lấy thứ tự khuyến nghị dùng chung cho trang chủ và phân trang.

    Đầu vào: user_id demo hoặc None. Đầu ra: list parent_asin hoặc None nếu ID lạ/khách.
    Cache toàn bộ thứ tự với TTL; Redis lỗi thì tính từ model, không che lỗi model.
    """
    if not user_id:
        return None
    model = get_model()
    client = get_cache()
    if client is None:
        return model.rank(user_id)
    if user_id not in model.user_indices:
        return None
    key = f'rec:rank:v1:{model.cache_version}:{user_id}'
    # Cache hit trả thứ tự đã tính; Redis lỗi thì bỏ qua cache ngay cho request này.
    try:
        cached = client.get(key)
    except RedisError:
        logger.warning('Redis unavailable; computing recommendation ranking')
        return model.rank(user_id)
    if cached is not None:
        try:
            ranked = json.loads(cached)
            # Nội dung do rank() tạo; chỉ kiểm tra định dạng khi đọc cache.
            if isinstance(ranked, list) and all(isinstance(item, str) for item in ranked):
                return ranked
        except (ValueError, UnicodeDecodeError):
            pass
        logger.warning('Invalid recommendation cache; recomputing ranking')
    # Cache miss/hỏng: tính một lần và lưu cả danh sách để các trang dùng chung.
    ranked = model.rank(user_id)
    # shortcut: miss đồng thời có thể tính trùng; thêm khóa khi đo thấy tải đáng kể.
    try:
        client.set(key, json.dumps(ranked), ex=get_settings().recommendation_cache_ttl)
    except RedisError:
        logger.warning('Redis write failed; returning computed ranking')
    return ranked

