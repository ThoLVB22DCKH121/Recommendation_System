"""Kiểm thử cấu hình và vòng đời pool, không cần database."""

from unittest.mock import Mock, patch
import os

import pytest
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
import psycopg
from pydantic import ValidationError
from psycopg_pool import PoolTimeout

from backend.app.core.config import Settings, PROJECT_DIR, get_settings, recommendation_demo_enabled
from backend.app.core.db import get_connection, create_pool
from backend.app.core.errors import database_error_handler
from backend.app.main import app, lifespan


def test_settings_precedence_and_validation(monkeypatch, tmp_path):
    """Đầu vào: .env giả và biến môi trường ghi đè. Đầu ra: ưu tiên môi trường, DSN, kiểm tra port."""
    env = tmp_path / '.env'
    env.write_text('POSTGRES_DB=from_file\nPOSTGRES_PASSWORD=unused\n', encoding='utf-8')
    monkeypatch.setenv('PGDATABASE', 'from_environment')
    monkeypatch.setenv('DATABASE_URL', 'postgresql://example/test')
    settings = Settings(_env_file=env)
    assert settings.pgdatabase == 'from_environment'
    dsn, options = settings.database_options()
    assert dsn == 'postgresql://example/test'
    assert 'password' not in options
    monkeypatch.setenv('PGPORT', '70000')
    with pytest.raises(ValidationError):
        Settings(_env_file=env)


def test_artifact_path_is_independent_of_working_directory(monkeypatch, tmp_path):
    """Đầu vào: thư mục chạy khác và artifact tương đối. Đầu ra: đường dẫn tính từ gốc dự án."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('RECOMMENDATION_ARTIFACTS', 'ml/artifacts/lightgcn')
    assert Settings(_env_file=None).recommendation_artifacts == PROJECT_DIR / 'ml/artifacts/lightgcn'


def test_lifespan_opens_and_closes_pool():
    """Đầu vào: pool giả. Đầu ra: mở một lần khi startup, đóng một lần khi shutdown."""
    pool = Mock()
    with patch('backend.app.main.create_pool', return_value=pool):
        with TestClient(app):
            pool.open.assert_called_once()
            pool.close.assert_not_called()
        pool.close.assert_called_once()


def test_pool_timeout_is_sanitized():
    """Đầu vào: lỗi chờ pool chứa chi tiết nội bộ. Đầu ra: HTTP 503 không lộ chi tiết."""
    def unavailable():
        """Đầu vào: không có. Đầu ra: phát sinh PoolTimeout giả để kiểm tra handler."""
        raise PoolTimeout('private pool details')

    app.dependency_overrides[get_connection] = unavailable
    with TestClient(app) as client:
        response = client.get('/api/products')
    assert response.status_code == 503
    assert response.json() == {'detail': 'Product service unavailable'}


def test_settings_are_shared_until_explicit_reload(monkeypatch):
    """Đầu vào: thay biến môi trường sau lần đọc đầu. Đầu ra: cấu hình không đổi cho đến khi xóa cache."""
    monkeypatch.setenv('RECOMMENDATION_DEMO_ENABLED', 'true')
    first = get_settings()
    monkeypatch.setenv('RECOMMENDATION_DEMO_ENABLED', 'false')
    assert get_settings() is first
    assert recommendation_demo_enabled() is True
    get_settings.cache_clear()
    assert recommendation_demo_enabled() is False


@pytest.mark.skipif(not os.getenv('TEST_DATABASE_URL'), reason='Set TEST_DATABASE_URL')
def test_failed_request_rolls_back_and_reuses_clean_connection():
    """Kiểm tra pool thật qua HTTP khi truy vấn lỗi.

    Đầu vào: pool một kết nối tới TEST_DATABASE_URL, bảng TEMP riêng và request chia cho 0.
    Đầu ra: request lỗi trả 503; request sau dùng cùng kết nối, không còn dữ liệu chưa commit.
    """
    settings = Settings(_env_file=None, database_url=os.environ['TEST_DATABASE_URL'], db_pool_max_size=1)
    pool = create_pool(settings)
    probe = FastAPI(lifespan=lifespan)
    probe.add_exception_handler(psycopg.Error, database_error_handler)

    @probe.post('/prepare')
    def prepare(connection=Depends(get_connection)):
        """Đầu vào: kết nối từ dependency thật. Đầu ra: PID; tạo bảng TEMP và commit một hàng."""
        connection.execute('CREATE TEMP TABLE pool_probe (value TEXT)')
        connection.execute("INSERT INTO pool_probe VALUES ('committed')")
        return {'pid': connection.info.backend_pid}

    @probe.post('/fail')
    def fail(connection=Depends(get_connection)):
        """Đầu vào: kết nối pool. Đầu ra: lỗi SQL sau khi ghi, buộc dependency rollback transaction."""
        connection.execute("INSERT INTO pool_probe VALUES ('must rollback')")
        connection.execute('SELECT 1 / 0')

    @probe.get('/check')
    def check(connection=Depends(get_connection)):
        """Đầu vào: kết nối được mượn lại. Đầu ra: PID và các hàng đã commit, chứng minh kết nối dùng tiếp được."""
        return {'pid': connection.info.backend_pid, 'rows': connection.execute('SELECT value FROM pool_probe').fetchall()}

    with patch('backend.app.main.create_pool', return_value=pool):
        with TestClient(probe) as client:
            pid = client.post('/prepare').json()['pid']
            assert client.post('/fail').status_code == 503
            result = client.get('/check')
            assert result.status_code == 200
            assert result.json() == {'pid': pid, 'rows': [{'value': 'committed'}]}
    assert pool.closed
