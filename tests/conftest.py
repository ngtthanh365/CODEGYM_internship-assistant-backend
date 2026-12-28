"""Fixture dùng chung: mọi test mặc định KHÔNG gọi DB hay LLM thật."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.retrieval import reset_retriever_cache
from tests.fakes import FAKE_CHUNK, FakeLLM


@pytest.fixture(autouse=True)
def stub_external_services(monkeypatch):
    """Chặn DB và LLM thật; test nào cần hành vi khác thì tự ghi đè."""
    reset_retriever_cache()
    monkeypatch.setattr(
        "app.services.ask_service.search_chunks", lambda question: [FAKE_CHUNK]
    )
    monkeypatch.setattr("app.services.ask_service.build_llm_client", lambda: FakeLLM())
    monkeypatch.setattr("app.routers.ask.record_ask", lambda *args, **kwargs: None)
    yield
    reset_retriever_cache()


@pytest.fixture
def client() -> TestClient:
    """Client giả lập gọi API mà không cần chạy server thật."""
    return TestClient(app)