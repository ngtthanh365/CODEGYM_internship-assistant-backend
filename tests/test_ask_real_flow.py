"""Kiểm thử luồng thật của POST /ask (NCL-04-CV-04): DB -> TF-IDF -> LLM -> nguồn.

DB và LLM đều là bản giả, nhưng phần tìm kiếm TF-IDF chạy thật.
"""

import pytest
from fastapi.testclient import TestClient

from app.errors import UpstreamUnavailableError
from app.main import app
from app.services import retrieval
from tests.fakes import FakeConnection, FakeLLM


@pytest.fixture
def real_flow(monkeypatch):
    """Dùng tìm kiếm thật trên DB giả và một LLM giả để soi prompt."""
    llm = FakeLLM()
    monkeypatch.setattr(
        "app.services.ask_service.search_chunks", retrieval.search_chunks
    )
    monkeypatch.setattr("app.services.retrieval.get_connection", FakeConnection)
    monkeypatch.setattr("app.services.ask_service.build_llm_client", lambda: llm)
    return llm


def test_relevant_question_is_answered_with_page_source(real_flow):
    client = TestClient(app)

    response = client.post(
        "/ask", json={"question": "Xin nghỉ phép thế nào?", "request_id": "r-1"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "answered"
    assert body["request_id"] == "r-1"
    assert body["sources"][0]["chunk_id"] == "fake-0001"
    assert body["sources"][0]["title"] == "Quy định nghỉ phép"
    assert body["sources"][0]["page"] == 3
    # LLM chỉ nhận nội dung đoạn sổ tay tìm được và câu hỏi.
    _, user_prompt = real_flow.calls[0]
    assert "gửi đơn xin nghỉ phép cho mentor" in user_prompt
    assert "Xin nghỉ phép thế nào?" in user_prompt


def test_off_topic_question_returns_no_information_without_llm(real_flow):
    client = TestClient(app)

    response = client.post("/ask", json={"question": "Hôm nay thời tiết ra sao?"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "no_information"
    assert body["sources"] == []
    assert real_flow.calls == []


def test_database_down_returns_503(monkeypatch):
    def fail():
        raise UpstreamUnavailableError("DB giả lập bị lỗi")

    monkeypatch.setattr(
        "app.services.ask_service.search_chunks", retrieval.search_chunks
    )
    monkeypatch.setattr("app.services.retrieval.get_connection", fail)
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post(
        "/ask", json={"question": "Xin nghỉ phép?", "request_id": "r-2"}
    )

    assert response.status_code == 503
    body = response.json()
    assert body["detail"]["code"] == "UPSTREAM_UNAVAILABLE"
    assert body["request_id"] == "r-2"


def test_llm_down_returns_503(monkeypatch):
    class FailingLLM:
        def generate(self, system_prompt, user_prompt):
            raise UpstreamUnavailableError("LLM giả lập bị lỗi")

    monkeypatch.setattr(
        "app.services.ask_service.search_chunks", retrieval.search_chunks
    )
    monkeypatch.setattr("app.services.retrieval.get_connection", FakeConnection)
    monkeypatch.setattr(
        "app.services.ask_service.build_llm_client", lambda: FailingLLM()
    )
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post("/ask", json={"question": "Xin nghỉ phép?"})

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "UPSTREAM_UNAVAILABLE"