"""Các hàm tiện ích dùng chung cho toàn bộ backend."""

import uuid


def generate_request_id() -> str:
    """Tạo mã truy vết ngẫu nhiên khi Frontend không gửi request_id."""
    return str(uuid.uuid4())