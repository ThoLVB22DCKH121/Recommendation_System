"""Cấu hình riêng của service khuyến nghị; không đọc thông tin PostgreSQL."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = SERVICE_DIR.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=SERVICE_DIR / '.env', extra='ignore')
    recommendation_artifacts: Path = PROJECT_DIR / 'ml/artifacts/lightgcn'
    redis_url: SecretStr = SecretStr('')
    recommendation_cache_ttl: int = Field(default=1800, ge=1)
    redis_timeout_seconds: float = Field(default=0.2, gt=0, le=5)

    @field_validator('recommendation_artifacts')
    @classmethod
    def resolve_artifacts(cls, value):
        """Đầu vào: đường dẫn artifact. Đầu ra: đường dẫn tuyệt đối từ gốc repo khi chạy local."""
        return (PROJECT_DIR / value).resolve() if not value.is_absolute() else value.resolve()


@lru_cache(maxsize=1)
def get_settings():
    """Đầu vào: môi trường/.env của service. Đầu ra: cấu hình cache trong tiến trình."""
    return Settings()
