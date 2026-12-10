"""Cô lập cache và cấu hình SASRecText giữa các kiểm thử."""
import pytest
from sasrectext_demo import api
from .test_ranker import sas_bundle


@pytest.fixture(autouse=True)
def clear_component_state():
    """Đầu vào: không có. Đầu ra: xóa dependency/cache trước và sau test; không chạm mô hình khác."""
    api._load_ranker.cache_clear()
    api.app.dependency_overrides.clear()
    yield
    api.app.dependency_overrides.clear()
    api._load_ranker.cache_clear()
