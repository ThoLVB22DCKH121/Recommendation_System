"""Cấu hình riêng của service khuyến nghị; không đọc thông tin PostgreSQL."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

SERVICE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = SERVICE_DIR.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=SERVICE_DIR / '.env', extra='ignore')
    recommendation_artifacts: Path = PROJECT_DIR / 'ml/artifacts/lightgcn'
    sasrectext_artifacts: Path = PROJECT_DIR / 'ml/artifacts/sasrectext'
    gru4rec_artifacts: Path = PROJECT_DIR / 'ml/artifacts/gru4rec-style'


@lru_cache(maxsize=1)
def get_settings():
    return Settings()
