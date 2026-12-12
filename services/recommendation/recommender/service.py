"""Nạp mỗi mô hình một lần; tính ranking mới theo user và mô hình được chọn."""

from functools import lru_cache
from threading import Lock
from typing import Literal

from recommender.config import get_settings
from recommender.lightgcn import LightGCN

ModelName = Literal['lightgcn', 'sasrectext', 'gru4rec']
_load_lock = Lock()


class ModelUnavailable(RuntimeError):
    """Không thể nạp hoặc chạy artifacts của mô hình."""


@lru_cache(maxsize=3)
def _load_model(directory, model_name):
    """Đầu vào: thư mục và tên model; đầu ra: model đã nạp, dùng chung trong tiến trình."""
    try:
        if model_name == 'lightgcn':
            return LightGCN(directory)
        if model_name == 'gru4rec':
            from recommender.gru4rec import GRU4RecRecommender
            return GRU4RecRecommender(directory)
        from recommender.sasrectext import SASRecTextRecommender
        return SASRecTextRecommender(directory)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        raise ModelUnavailable(f'Cannot load {model_name}') from exc


def get_model(model_name: ModelName = 'lightgcn'):
    """Đầu vào: tên mô hình; đầu ra: instance tương ứng, khóa để tránh nạp trùng giữa các request."""
    settings = get_settings()
    directory = {
        'lightgcn': settings.recommendation_artifacts,
        'sasrectext': settings.sasrectext_artifacts,
        'gru4rec': settings.gru4rec_artifacts,
    }[model_name]
    with _load_lock:
        return _load_model(directory, model_name)


def get_ranked_products(user_id, model_name: ModelName = 'lightgcn'):
    """Đầu vào: user_id và tên model; đầu ra: ranking parent_asin, None nếu hồ sơ không tồn tại."""
    return get_model(model_name).rank(user_id)


def get_user_history(user_id):
    """Lấy lịch sử dùng chung để đối chiếu ba mô hình.

    Đầu vào: user_id; đầu ra: parent_asin từ train LightGCN hoặc None nếu hồ sơ lạ.
    """
    return get_model('lightgcn').history(user_id)
