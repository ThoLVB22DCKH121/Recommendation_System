"""Cấu hình riêng của service khuyến nghị; không đọc thông tin PostgreSQL."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = SERVICE_DIR.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=SERVICE_DIR / '.env', extra='ignore')
    recommendation_artifacts: Path = PROJECT_DIR / 'ml/artifacts/lightgcn'
    recommendation_model: Literal['lightgcn', 'sasrectext'] = 'lightgcn'
    sasrectext_history_scope: Literal['train', 'all_observed'] = 'all_observed'

    @field_validator('recommendation_artifacts')
    @classmethod
    def resolve_artifacts(cls, value):
        """Đầu vào: đường dẫn artifact. Đầu ra: đường dẫn tuyệt đối từ gốc repo khi chạy local."""
        return (PROJECT_DIR / value).resolve() if not value.is_absolute() else value.resolve()


@lru_cache(maxsize=1)
def get_settings():
    return Settings()
