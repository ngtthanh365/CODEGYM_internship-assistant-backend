"""Kiểm thử POST /feedback và GET /stats theo hợp đồng đã chốt với Frontend."""

import pytest
from fastapi.testclient import TestClient

from app.errors import (
    AlreadyRatedError,
    AnswerNotFoundError,
    UpstreamUnavailableError,
)
from app.main import app

EMPTY_STATS = {
    "total_questions": 0,
    "answered_count": 0,
    "no_information_count": 0,
    "rated_count": 0,
    "helpful_count": 0,
    "not_helpful_count": 0,
    "helpful_rate": 0.0,
    "questions_by_day": [],
    "not_helpful_questions": [],
    "unanswered_questions": [],
}


def safe_client() -> TestClient:
    """Client nhận được response 500/503 thật thay vì ném lỗi ra test."""
    return TestClient(app, raise_server_exceptions=False)


# --- POST /feedback -----------------------------------------------------------


@pytest.mark.parametrize("rating", ["helpful", "not_helpful"])
def test_feedback_saved_returns_200(monkeypatch, rating):
    calls = []
    monkeypatch.setattr(
        "app.routers.feedback.save_rating",
        lambda request_id, value: calls.append((request_id, value)),
    )

    response = safe_client().post(
        "/feedback", json={"request_id": " req-1 ", "rating": rating}
    )

    assert response.status_code == 200
    assert response.json() == {"status": "saved", "request_id": "req-1"}
    assert calls == [("req-1", rating)]


def test_feedback_already_rated_returns_409(monkeypatch):
    def raise_conflict(request_id, value):
        raise AlreadyRatedError()

    monkeypatch.setattr("app.routers.feedback.save_rating", raise_conflict)

    response = safe_client().post(
        "/feedback", json={"request_id": "req-1", "rating": "helpful"}
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": {
            "code": "ALREADY_RATED",
            "message": "Câu trả lời này đã được đánh giá.",
        },
        "request_id": "req-1",
    }


def test_feedback_unknown_request_returns_404(monkeypatch):
    def raise_not_found(request_id, value):
        raise AnswerNotFoundError()

    monkeypatch.setattr("app.routers.feedback.save_rating", raise_not_found)

    response = safe_client().post(
        "/feedback", json={"request_id": "khong-co", "rating": "helpful"}
    )

    assert response.status_code == 404
    body = response.json()
    assert body["detail"]["code"] == "NOT_FOUND"
    assert body["request_id"] == "khong-co"


def test_feedback_database_down_returns_503(monkeypatch):
    def raise_unavailable(request_id, value):
        raise UpstreamUnavailableError("DB giả lập bị lỗi")

    monkeypatch.setattr("app.routers.feedback.save_rating", raise_unavailable)

    response = safe_client().post(
        "/feedback", json={"request_id": "req-1", "rating": "helpful"}
    )

    assert response.status_code == 503
    body = response.json()
    assert body["detail"]["code"] == "UPSTREAM_UNAVAILABLE"
    assert body["request_id"] == "req-1"
    assert "Traceback" not in response.text


@pytest.mark.parametrize(
    "payload",
    [
        {"request_id": "req-1", "rating": "tuyet_voi"},
        {"request_id": "req-1", "rating": 1},
        {"request_id": "req-1"},
        {"rating": "helpful"},
        {"request_id": "   ", "rating": "helpful"},
        {"request_id": 12345, "rating": "helpful"},
    ],
)
def test_feedback_invalid_payload_returns_422(payload):
    response = safe_client().post("/feedback", json=payload)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


# --- GET /stats ---------------------------------------------------------------


def test_stats_returns_contract_shape(monkeypatch):
    monkeypatch.setattr("app.routers.stats.get_usage_stats", lambda: dict(EMPTY_STATS))

    response = safe_client().get("/stats")

    assert response.status_code == 200
    assert response.json() == EMPTY_STATS


def test_stats_with_data_keeps_fields_and_types(monkeypatch):
    data = dict(EMPTY_STATS)
    data.update(
        total_questions=7,
        answered_count=5,
        no_information_count=2,
        rated_count=4,
        helpful_count=3,
        not_helpful_count=1,
        helpful_rate=0.75,
        questions_by_day=[{"date": "2026-12-31", "count": 7}],
        not_helpful_questions=[
            {
                "request_id": "req-1",
                "question": "Câu hỏi?",
                "answer": "Trả lời",
                "created_at": "2026-12-31T03:00:00+00:00",
            }
        ],
        unanswered_questions=[
            {
                "request_id": "req-2",
                "question": "Lạc đề?",
                "created_at": "2026-12-31T03:05:00+00:00",
            }
        ],
    )
    monkeypatch.setattr("app.routers.stats.get_usage_stats", lambda: data)

    response = safe_client().get("/stats")

    assert response.status_code == 200
    assert response.json() == data


def test_stats_database_down_returns_503(monkeypatch):
    def raise_unavailable():
        raise UpstreamUnavailableError("DB giả lập bị lỗi")

    monkeypatch.setattr("app.routers.stats.get_usage_stats", raise_unavailable)

    response = safe_client().get("/stats")

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "UPSTREAM_UNAVAILABLE"
    assert response.json()["request_id"]