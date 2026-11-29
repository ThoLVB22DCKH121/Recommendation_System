"""Fixtures dùng chung; không tự dùng database production để kiểm thử."""

import pytest

from backend.app.main import app
from backend.app.core.config import get_settings


@pytest.fixture(autouse=True)
def reset_dependencies():
    """Cô lập dependency override giữa các bài kiểm thử.

    Đầu vào: không có; dùng FastAPI app được kiểm thử.
    Đầu ra: fixture yield None, xóa override trước và sau mỗi bài.
    """
    app.dependency_overrides.clear()
    get_settings.cache_clear()
    yield
    app.dependency_overrides.clear()
    get_settings.cache_clear()
