"""Cấu trúc cấu hình và danh sách hồ sơ đăng nhập demo."""

from pydantic import BaseModel


class DemoSettings(BaseModel):
    enabled: bool


class DemoUsers(BaseModel):
    users: list[str]
    total: int
    next_offset: int | None
