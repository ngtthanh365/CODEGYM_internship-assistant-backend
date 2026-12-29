"""Kiểm thử lớp keo DB + TF-IDF và ngưỡng điểm (DB giả, không kết nối mạng)."""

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


def make_chunk(chunk_id: str, score: float) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id, title="Tài liệu thử", page=1, content="Nội dung giả.", score=score
    )


def test_threshold_is_the_value_chosen_by_dev_4():
    assert retrieval.MIN_SCORE == 0.10


# --- Quy tắc ngưỡng (thuần, không cần DB) ------------------------------------


@pytest.mark.parametrize(
    "scores, expected_ids",
    [
        ([0.30, 0.12, 0.09], ["c1", "c2"]),  # đoạn dưới ngưỡng bị bỏ
        ([0.2583], ["c1"]),
        ([0.10, 0.10], ["c1", "c2"]),  # đúng bằng ngưỡng thì giữ
        ([0.0999, 0.05], []),  # top-1 dưới ngưỡng thì bỏ hết
        ([0.0933, 0.0933], []),
        ([0.0, 0.0, 0.0], []),
        ([], []),
    ],
)
def test_filter_by_threshold_follows_top1_rule(scores, expected_ids):
    chunks = [make_chunk(f"c{i}", score) for i, score in enumerate(scores, start=1)]

    kept = retrieval.filter_by_threshold(chunks)

    assert [chunk.chunk_id for chunk in kept] == expected_ids


def test_filter_does_not_depend_on_input_order():
    chunks = [make_chunk("thap", 0.05), make_chunk("cao", 0.30)]

    kept = retrieval.filter_by_threshold(chunks)

    assert [chunk.chunk_id for chunk in kept] == ["cao"]


def test_filter_accepts_custom_threshold():
    chunks = [make_chunk("c1", 0.15)]

    assert retrieval.filter_by_threshold(chunks, min_score=0.2) == []
    assert len(retrieval.filter_by_threshold(chunks, min_score=0.1)) == 1


# --- Tìm kiếm trên DB giả -----------------------------------------------------


def test_search_returns_retrieved_chunks_with_best_match_first(fake_db):
    results = retrieval.search_chunks("Xin nghỉ phép thế nào?")

    assert all(isinstance(item, RetrievedChunk) for item in results)
    assert results[0].chunk_id == "fake-0001"
    assert results[0].title == "Quy định nghỉ phép"
    assert results[0].page == 3
    assert "nghỉ phép" in results[0].content
    assert results[0].score >= retrieval.MIN_SCORE


def test_search_keeps_at_most_three_chunks_all_above_threshold(fake_db):
    results = retrieval.search_chunks("thực tập sinh")

    assert 1 <= len(results) <= 3
    assert all(item.score >= retrieval.MIN_SCORE for item in results)


def test_search_drops_second_chunk_below_threshold(fake_db):
    # Đoạn thứ hai chỉ đạt khoảng 0.09 nên phải bị bỏ, dù đoạn đầu rất liên quan.
    results = retrieval.search_chunks("Giờ làm việc từ mấy giờ?")

    assert [item.chunk_id for item in results] == ["fake-0002"]


def test_search_with_scores_returns_unfiltered_candidates(fake_db):
    candidates = retrieval.search_with_scores("Hôm nay thời tiết ra sao?")

    assert len(candidates) == 3
    assert all(item.score == 0.0 for item in candidates)


def test_off_topic_question_returns_no_chunks(fake_db):
    assert retrieval.search_chunks("Hôm nay thời tiết ra sao?") == []


def test_low_top1_score_returns_no_chunks(fake_db, monkeypatch):
    monkeypatch.setattr(
        "app.services.retrieval.search_with_scores",
        lambda question, top_k=3: [make_chunk("c1", 0.0999), make_chunk("c2", 0.05)],
    )

    assert retrieval.search_chunks("Câu hỏi bất kỳ?") == []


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