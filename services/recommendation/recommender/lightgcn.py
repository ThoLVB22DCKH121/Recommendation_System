"""Suy luận LightGCN từ embedding đã huấn luyện."""

import numpy as np
import pyarrow.parquet as pq

def _mapping(path, index_column, id_column):
    """Đọc ID theo chỉ số embedding, không theo thứ tự hàng Parquet.
    """
    table = pq.read_table(path, columns=[index_column, id_column])
    indices = table[index_column].to_numpy()
    identifiers = table[id_column].to_pylist()

    # Thứ tự dòng Parquet có thể khác chỉ số vector; sắp lại theo cột index.
    return [identifiers[i] for i in np.argsort(indices)]


class LightGCN:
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

    def history(self, user_id):
        """Lấy sản phẩm đã tương tác trong train, giữ thứ tự dòng của từng user.

        Đầu vào: user_id Amazon; đầu ra: danh sách parent_asin, None nếu không có hồ sơ.
        Dùng dữ liệu đã nạp, không tính điểm hoặc đọc các split validation/test.
        """
        user = self.user_indices.get(user_id)
        if user is None:
            return None
        indices = self.seen_items[self.offsets[user]:self.offsets[user + 1]]
        return [self.parent_asins[index] for index in indices]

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
