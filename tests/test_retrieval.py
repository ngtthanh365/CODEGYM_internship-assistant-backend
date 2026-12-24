"""Kiểm thử lớp keo DB + TF-IDF (dùng DB giả, không kết nối mạng)."""

import psycopg2
import pytest

from app.errors import UpstreamUnavailableError
from app.schemas import RetrievedChunk
from app.services import retrieval
from tests.fakes import FakeConnection


@pytest.fixture
def fake_db(monkeypatch):
    """Giả lập DB: ghi lại các kết nối đã mở để kiểm tra."""
    opened = []

    def fake_get_connection():
        connection = FakeConnection()
        opened.append(connection)
        return connection

    monkeypatch.setattr("app.services.retrieval.get_connection", fake_get_connection)
    return opened


def test_search_returns_retrieved_chunks_with_best_match_first(fake_db):
    results = retrieval.search_chunks("Xin nghỉ phép thế nào?")

    assert all(isinstance(item, RetrievedChunk) for item in results)
    assert results[0].chunk_id == "fake-0001"
    assert results[0].title == "Quy định nghỉ phép"
    assert results[0].page == 3
    assert "nghỉ phép" in results[0].content
    assert 0 < results[0].score <= 1


def test_search_returns_at_most_three_chunks(fake_db):
    results = retrieval.search_chunks("thực tập sinh")

    assert 1 <= len(results) <= 3


def test_off_topic_question_returns_no_chunks(fake_db):
    assert retrieval.search_chunks("Hôm nay thời tiết ra sao?") == []


def test_empty_table_returns_no_chunks(monkeypatch):
    monkeypatch.setattr(
        "app.services.retrieval.get_connection", lambda: FakeConnection(rows=[])
    )

    assert retrieval.search_chunks("Xin nghỉ phép?") == []


def test_connection_is_closed_after_loading(fake_db):
    retrieval.search_chunks("Xin nghỉ phép?")

    assert len(fake_db) == 1
    assert fake_db[0].closed is True


def test_database_is_read_once_within_cache_ttl(fake_db):
    retrieval.search_chunks("Xin nghỉ phép?")
    retrieval.search_chunks("Giờ làm việc?")

    assert len(fake_db) == 1


def test_database_is_read_again_after_cache_expires(fake_db, monkeypatch):
    monkeypatch.setattr("app.services.retrieval.CACHE_TTL_SECONDS", 0)

    retrieval.search_chunks("Xin nghỉ phép?")
    retrieval.search_chunks("Giờ làm việc?")

    assert len(fake_db) == 2


def test_query_error_raises_upstream_unavailable_and_closes_connection(monkeypatch):
    connection = FakeConnection(error=psycopg2.OperationalError("loi gia lap"))
    monkeypatch.setattr("app.services.retrieval.get_connection", lambda: connection)

    with pytest.raises(UpstreamUnavailableError):
        retrieval.search_chunks("Xin nghỉ phép?")

    assert connection.closed is True


def test_connection_error_is_passed_through(monkeypatch):
    def fail():
        raise UpstreamUnavailableError("DB giả lập bị lỗi")

    monkeypatch.setattr("app.services.retrieval.get_connection", fail)

    with pytest.raises(UpstreamUnavailableError):
        retrieval.search_chunks("Xin nghỉ phép?")