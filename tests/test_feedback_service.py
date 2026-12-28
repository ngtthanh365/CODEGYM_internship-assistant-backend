"""Kiểm thử lưu lượt hỏi, lưu đánh giá và thống kê (DB giả, không kết nối mạng)."""

from datetime import date, datetime, timezone

import pytest

from app.errors import (
    AlreadyRatedError,
    AnswerNotFoundError,
    UpstreamUnavailableError,
)
from app.services import feedback_service as service
from tests.fake_feedback_db import ScriptedConnection, db_error

CREATED_AT = datetime(2026, 12, 31, 3, 0, tzinfo=timezone.utc)


def use_connection(monkeypatch, connection):
    monkeypatch.setattr("app.services.feedback_service.get_connection", lambda: connection)


# --- record_ask ---------------------------------------------------------------


def test_record_ask_inserts_one_row_and_commits(monkeypatch):
    connection = ScriptedConnection()
    use_connection(monkeypatch, connection)

    service.record_ask("req-1", "Xin nghỉ phép?", "answered", "Câu trả lời")

    query, params = connection.cursor_obj.executed[0]
    assert "INSERT INTO feedback" in query
    assert "ON CONFLICT (request_id) DO NOTHING" in query
    assert params == ("req-1", "Xin nghỉ phép?", "Câu trả lời", "answered")
    assert connection.committed is True
    assert connection.closed is True


def test_record_ask_never_raises_when_database_is_unreachable(monkeypatch):
    def fail():
        raise UpstreamUnavailableError("DB giả lập bị lỗi")

    monkeypatch.setattr("app.services.feedback_service.get_connection", fail)

    assert service.record_ask("req-1", "Câu hỏi?", "answered", "Trả lời") is None


def test_record_ask_never_raises_on_sql_error(monkeypatch):
    connection = ScriptedConnection(error=db_error())
    use_connection(monkeypatch, connection)

    assert service.record_ask("req-1", "Câu hỏi?", "error", None) is None
    assert connection.rolled_back is True
    assert connection.closed is True


# --- save_rating --------------------------------------------------------------


@pytest.mark.parametrize("label, value", [("helpful", 1), ("not_helpful", 0)])
def test_save_rating_maps_label_to_number_and_commits(monkeypatch, label, value):
    connection = ScriptedConnection(script=[{"rowcount": 1}])
    use_connection(monkeypatch, connection)

    service.save_rating("req-1", label)

    query, params = connection.cursor_obj.executed[0]
    assert "UPDATE feedback" in query
    assert "rating IS NULL" in query
    assert params == (value, "req-1", ["answered", "no_information"])
    assert connection.committed is True
    assert connection.closed is True


def test_save_rating_twice_raises_already_rated(monkeypatch):
    connection = ScriptedConnection(
        script=[{"rowcount": 0}, {"rows": [("answered", 1)]}]
    )
    use_connection(monkeypatch, connection)

    with pytest.raises(AlreadyRatedError):
        service.save_rating("req-1", "helpful")

    assert connection.closed is True


def test_save_rating_unknown_request_raises_not_found(monkeypatch):
    connection = ScriptedConnection(script=[{"rowcount": 0}, {"rows": []}])
    use_connection(monkeypatch, connection)

    with pytest.raises(AnswerNotFoundError):
        service.save_rating("khong-co", "helpful")


def test_save_rating_for_error_row_raises_not_found(monkeypatch):
    connection = ScriptedConnection(
        script=[{"rowcount": 0}, {"rows": [("error", None)]}]
    )
    use_connection(monkeypatch, connection)

    with pytest.raises(AnswerNotFoundError):
        service.save_rating("req-loi", "helpful")


def test_save_rating_sql_error_raises_upstream_unavailable(monkeypatch):
    connection = ScriptedConnection(error=db_error())
    use_connection(monkeypatch, connection)

    with pytest.raises(UpstreamUnavailableError):
        service.save_rating("req-1", "helpful")

    assert connection.rolled_back is True
    assert connection.closed is True


def test_save_rating_connection_error_is_passed_through(monkeypatch):
    def fail():
        raise UpstreamUnavailableError("DB giả lập bị lỗi")

    monkeypatch.setattr("app.services.feedback_service.get_connection", fail)

    with pytest.raises(UpstreamUnavailableError):
        service.save_rating("req-1", "helpful")


# --- get_usage_stats ----------------------------------------------------------


def build_stats_script(counts, days=(), not_helpful=(), unanswered=()):
    return [
        {"rows": [counts]},
        {"rows": list(days)},
        {"rows": list(not_helpful)},
        {"rows": list(unanswered)},
    ]


def test_stats_are_all_zero_and_empty_when_there_is_no_data(monkeypatch):
    connection = ScriptedConnection(script=build_stats_script((0, 0, 0, 0)))
    use_connection(monkeypatch, connection)

    stats = service.get_usage_stats()

    assert stats == {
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
    assert connection.closed is True


def test_stats_compute_totals_and_helpful_rate(monkeypatch):
    # 5 câu đã trả lời, 2 câu không có thông tin, 3 hữu ích, 1 chưa hữu ích.
    connection = ScriptedConnection(script=build_stats_script((5, 2, 3, 1)))
    use_connection(monkeypatch, connection)

    stats = service.get_usage_stats()

    assert stats["total_questions"] == 7
    assert stats["answered_count"] == 5
    assert stats["no_information_count"] == 2
    assert stats["rated_count"] == 4
    assert stats["helpful_count"] == 3
    assert stats["not_helpful_count"] == 1
    assert stats["helpful_rate"] == 0.75


def test_stats_helpful_rate_is_zero_when_nobody_rated(monkeypatch):
    connection = ScriptedConnection(script=build_stats_script((4, 1, 0, 0)))
    use_connection(monkeypatch, connection)

    stats = service.get_usage_stats()

    assert stats["total_questions"] == 5
    assert stats["rated_count"] == 0
    assert stats["helpful_rate"] == 0.0


def test_stats_days_are_sorted_oldest_first_and_lists_are_shortened(monkeypatch):
    long_text = "a" * 500
    connection = ScriptedConnection(
        script=build_stats_script(
            (1, 1, 0, 1),
            days=[(date(2026, 12, 31), 5), (date(2026, 12, 30), 2)],  # DB trả mới → cũ
            not_helpful=[("req-1", long_text, long_text, CREATED_AT)],
            unanswered=[("req-2", "Câu lạc đề?", CREATED_AT)],
        )
    )
    use_connection(monkeypatch, connection)

    stats = service.get_usage_stats()

    assert stats["questions_by_day"] == [
        {"date": "2026-12-30", "count": 2},
        {"date": "2026-12-31", "count": 5},
    ]
    item = stats["not_helpful_questions"][0]
    assert len(item["question"]) == service.TEXT_PREVIEW_LENGTH
    assert item["question"].endswith("…")
    assert len(item["answer"]) == service.TEXT_PREVIEW_LENGTH
    assert item["created_at"] == "2026-12-31T03:00:00+00:00"
    assert stats["unanswered_questions"] == [
        {
            "request_id": "req-2",
            "question": "Câu lạc đề?",
            "created_at": "2026-12-31T03:00:00+00:00",
        }
    ]


def test_stats_sql_error_raises_upstream_unavailable(monkeypatch):
    connection = ScriptedConnection(error=db_error())
    use_connection(monkeypatch, connection)

    with pytest.raises(UpstreamUnavailableError):
        service.get_usage_stats()

    assert connection.closed is True