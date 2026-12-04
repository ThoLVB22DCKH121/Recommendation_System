"""Kết nối Redis tùy chọn; cache có thể mất mà không mất dữ liệu gốc."""

from redis import Redis
from redis.backoff import NoBackoff
from redis.retry import Retry

_client = None


def open_cache(settings):
    """Đầu vào: Settings. Đầu ra: tạo client dùng chung nếu có URL; kết nối khi dùng lần đầu."""
    global _client
    url = settings.redis_url.get_secret_value()
    if url:
        _client = Redis.from_url(
            url, socket_connect_timeout=settings.redis_timeout_seconds,
            socket_timeout=settings.redis_timeout_seconds,
            retry=Retry(NoBackoff(), 0), max_connections=20,
        )


def get_cache():
    """Đầu vào: không có. Đầu ra: client Redis đang dùng hoặc None khi tắt cache."""
    return _client


def close_cache():
    """Đầu vào: không có. Đầu ra: đóng pool Redis và xóa client dùng chung."""
    global _client
    if _client is not None:
        _client.close()
        _client = None
