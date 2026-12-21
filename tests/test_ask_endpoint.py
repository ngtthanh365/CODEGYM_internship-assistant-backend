"""Kiểm thử POST /ask theo hợp đồng API (NCL-01-CN-001-CV-02)."""

import pytest
from fastapi.testclient import TestClient

from app.main import app


def test_valid_question_returns_answered(client):
    response = client.post(
        "/ask",
        json={"question": "Xin nghỉ phép thế nào?", "request_id": "abc-123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "answered"
    assert body["answer"]
    assert body["request_id"] == "abc-123"
    assert set(body["sources"][0]) == {"chunk_id", "title", "page", "score"}


def test_request_id_is_generated_when_missing(client):
    response = client.post("/ask", json={"question": "Giờ làm việc?"})

    assert response.status_code == 200
    assert response.json()["request_id"]


def test_question_is_trimmed_before_length_check(client):
    padded_question = "  " + "a" * 2000 + "  "

    response = client.post("/ask", json={"question": padded_question})

    assert response.status_code == 200


@pytest.mark.parametrize("question", ["", "   ", "\n\t"])
def test_empty_question_returns_422(client, question):
    response = client.post("/ask", json={"question": question})

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "question"]


def test_missing_question_returns_422(client):
    response = client.post("/ask", json={"request_id": "abc-123"})

    assert response.status_code == 422


def test_question_longer_than_2000_returns_422(client):
    response = client.post("/ask", json={"question": "a" * 2001})

    assert response.status_code == 422


def test_non_string_question_returns_422(client):
    response = client.post("/ask", json={"question": 12345})

    assert response.status_code == 422


def test_unexpected_error_returns_500_without_stack_trace(monkeypatch):
    def raise_error(question, request_id):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr("app.routers.ask.answer_question", raise_error)
    # raise_server_exceptions=False để test nhận được response 500 thật.
    safe_client = TestClient(app, raise_server_exceptions=False)

    response = safe_client.post(
        "/ask", json={"question": "Xin chào", "request_id": "abc-123"}
    )

    assert response.status_code == 500
    body = response.json()
    assert body["detail"]["code"] == "INTERNAL_ERROR"
    assert body["request_id"] == "abc-123"
    assert "secret internal detail" not in response.text
    assert "Traceback" not in response.text