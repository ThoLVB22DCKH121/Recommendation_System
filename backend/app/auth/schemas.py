"""Cấu trúc danh sách hồ sơ đăng nhập demo."""

from pydantic import BaseModel


class DemoUsers(BaseModel):
    users: list[str]
    total: int
    next_offset: int | None
