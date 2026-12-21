"""Fixture dùng chung cho các bài test."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client() -> TestClient:
    """Client giả lập gọi API mà không cần chạy server thật."""
    return TestClient(app)