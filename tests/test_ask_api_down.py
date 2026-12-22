"""Kiểm thử kịch bản "API tắt" của POST /ask (NCL-01-CN-001-CV-04).

Hai kịch bản còn lại (câu hợp lệ, câu trống) đã có trong test_ask_endpoint.py.
"""

import socket

import httpx
import pytest


def get_unused_port() -> int:
    """Lấy một cổng local đang không có server nào lắng nghe."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_client_gets_connection_error_when_api_is_down():
    """Khi API tắt, client phải nhận lỗi kết nối để giao diện hiện thông báo."""
    unused_port = get_unused_port()

    with pytest.raises(httpx.ConnectError):
        httpx.post(
            f"http://127.0.0.1:{unused_port}/ask",
            json={"question": "Xin chào"},
            timeout=5.0,
        )