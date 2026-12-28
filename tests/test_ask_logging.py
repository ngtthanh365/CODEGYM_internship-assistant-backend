"""Kiểm thử việc ghi nhận mỗi lượt /ask vào bảng feedback."""

from fastapi.testclient import TestClient

from app.errors import UpstreamUnavailableError
from app.main import app


def capture_records(monkeypatch):
    """Thay record_ask bằng hàm ghi lại các lần gọi."""
    records = []
    monkeypatch.setattr(
        "app.routers.ask.record_ask",
        lambda request_id, question, status, answer: records.append(
            (request_id, question, status, answer)
        ),
    )
    return records


def test_answered_question_is_recorded(monkeypatch):
    records = capture_records(monkeypatch)
    client = TestClient(app)

    response = client.post(
        "/ask", json={"question": "  Xin nghỉ phép?  ", "request_id": "req-1"}
    )

    body = response.json()
    assert response.status_code == 200
    assert records == [("req-1", "Xin nghỉ phép?", "answered", body["answer"])]


def test_no_information_question_is_recorded(monkeypatch):
    records = capture_records(monkeypatch)
    monkeypatch.setattr("app.services.ask_service.search_chunks", lambda question: [])
    client = TestClient(app)

    response = client.post("/ask", json={"question": "Lạc đề?", "request_id": "req-2"})

    assert response.json()["status"] == "no_information"
    assert records[0][0:3] == ("req-2", "Lạc đề?", "no_information")


def test_generated_request_id_is_the_one_recorded(monkeypatch):
    records = capture_records(monkeypatch)
    client = TestClient(app)

    response = client.post("/ask", json={"question": "Giờ làm việc?"})

    assert records[0][0] == response.json()["request_id"]


def test_failed_question_is_recorded_as_error_and_still_returns_503(monkeypatch):
    records = capture_records(monkeypatch)

    def raise_unavailable(question, request_id):
        raise UpstreamUnavailableError("LLM giả lập bị lỗi")

    monkeypatch.setattr("app.routers.ask.answer_question", raise_unavailable)
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post("/ask", json={"question": "Xin chào", "request_id": "req-3"})

    assert response.status_code == 503
    assert response.json()["request_id"] == "req-3"
    assert records == [("req-3", "Xin chào", "error", None)]


def test_invalid_question_is_not_recorded(monkeypatch):
    records = capture_records(monkeypatch)
    client = TestClient(app)

    response = client.post("/ask", json={"question": "   "})

    assert response.status_code == 422
    assert records == []