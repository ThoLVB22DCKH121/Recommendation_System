"""Cấu hình được kiểm tra kiểu dữ liệu, đọc từ môi trường và backend/.env."""

from pathlib import Path
from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / '.env', env_file_encoding='utf-8', extra='ignore')

    database_url: SecretStr = SecretStr('')
    pghost: str = '127.0.0.1'
    pgport: int = Field(default=5432, ge=1, le=65535)
    pgdatabase: str = Field(default='recommendation', validation_alias=AliasChoices('PGDATABASE', 'POSTGRES_DB'))
    pguser: str = Field(default='recommendation', validation_alias=AliasChoices('PGUSER', 'POSTGRES_USER'))
    pgpassword: SecretStr = Field(default=SecretStr(''), validation_alias=AliasChoices('PGPASSWORD', 'POSTGRES_PASSWORD'))
    db_pool_max_size: int = Field(default=10, ge=1, le=100)
    cors_origins: str = 'http://localhost:5173,http://127.0.0.1:5173'
    recommendation_demo_enabled: bool = False
    recommendation_artifacts: Path = PROJECT_DIR / 'ml/artifacts/lightgcn'

    @field_validator('recommendation_artifacts')
    @classmethod
    def resolve_artifacts(cls, value):
        """Cố định đường dẫn artifact, không phụ thuộc thư mục chạy lệnh.

        Đầu vào: value là Path tuyệt đối hoặc tương đối từ gốc dự án.
        Đầu ra: Path tuyệt đối tới bộ artifact; không nạp mô hình tại đây.
        """
        return (PROJECT_DIR / value).resolve() if not value.is_absolute() else value.resolve()

    def database_options(self):
        """Chuẩn bị tham số kết nối; DATABASE_URL được ưu tiên.

        Đầu vào: cấu hình đã được kiểm tra trên self.
        Đầu ra: tuple (dsn, options) dùng cho Psycopg; có timeout kết nối và truy vấn.
        """
        options = {'connect_timeout': 5, 'options': '-c statement_timeout=10000'}
        dsn = self.database_url.get_secret_value()
        if not dsn:
            options.update(host=self.pghost, port=self.pgport, dbname=self.pgdatabase,
                           user=self.pguser, password=self.pgpassword.get_secret_value())
        return dsn, options


@lru_cache(maxsize=1)
def get_settings():
    """Đọc cấu hình một lần cho mỗi tiến trình.

    Đầu vào: môi trường và backend/.env tại lần gọi đầu tiên.
    Đầu ra: Settings dùng chung; cần khởi động lại app khi thay đổi cấu hình.
    """
    return Settings()


def recommendation_artifacts():
    """Lấy đường dẫn mô hình. Đầu vào: môi trường/.env. Đầu ra: Path tuyệt đối."""
    return get_settings().recommendation_artifacts


def recommendation_demo_enabled():
    """Kiểm tra demo. Đầu vào: môi trường/.env. Đầu ra: bool; không phải xác thực."""
    return get_settings().recommendation_demo_enabled
