"""Kiểm thử luồng "không có thông tin" (NCL-01-CN-003).

Ba nguồn gây ra no_information: điểm dưới ngưỡng, bảng rỗng và LLM từ chối.
Cả ba đều phải trả `status = "no_information"`, `sources = []`, câu trả lời kèm
gợi ý hỏi mentor. Không test nào gọi DB hay LLM thật.
"""

import pytest
from fastapi.testclient import TestClient

from app.llm.prompts import NO_INFORMATION_ANSWER, NO_INFORMATION_MARKER
from app.main import app
from app.schemas import RetrievedChunk
from app.services import retrieval
from app.services.ask_service import answer_with_chunks
from tests.fakes import FakeConnection, FakeLLM

# Dữ liệu giả, KHÔNG phải nội dung sổ tay thật.
CHUNKS = [
    RetrievedChunk("fake-0001", "Tài liệu thử", 3, "Nội dung giả A.", 0.30),
    RetrievedChunk("fake-0002", "Tài liệu thử", 4, "Nội dung giả B.", 0.12),
]


def assert_no_information(body: dict, request_id: str) -> None:
    assert body["status"] == "no_information"
    assert body["answer"] == NO_INFORMATION_ANSWER
    assert "mentor" in body["answer"]
    assert body["sources"] == []
    assert body["request_id"] == request_id


# --- LLM từ chối ---------------------------------------------------------------


@pytest.mark.parametrize(
    "reply",
    [
        NO_INFORMATION_MARKER,
        f"`{NO_INFORMATION_MARKER}`.",
        "Mình chưa tìm thấy thông tin này trong sổ tay thực tập hiện có.",
        "Theo sổ tay thực tập, không có thông tin về mức phụ cấp.",
    ],
)
def test_llm_refusal_is_normalized_to_no_information(reply):
    llm = FakeLLM(answer=reply)

    response = answer_with_chunks("Phụ cấp bao nhiêu?", CHUNKS, "req-1", llm)

    assert_no_information(response.model_dump(), "req-1")
    assert len(llm.calls) == 1  # LLM đã được hỏi, rồi mới bị chuẩn hóa


def test_partial_answer_stays_answered_with_sources():
    llm = FakeLLM(
        answer="Bạn gửi đơn trước hai ngày. Sổ tay chưa đề cập mẫu đơn cụ thể."
    )

    response = answer_with_chunks("Xin nghỉ phép?", CHUNKS, "req-2", llm)

    assert response.status == "answered"
    assert [source.chunk_id for source in response.sources] == ["fake-0001", "fake-0002"]


def test_no_chunks_means_no_information_without_calling_llm():
    llm = FakeLLM()

    response = answer_with_chunks("Lạc đề?", [], "req-3", llm)

    assert_no_information(response.model_dump(), "req-3")
    assert llm.calls == []


# --- Ngưỡng điểm trong luồng /ask --------------------------------------------


@pytest.fixture
def real_search(monkeypatch):
    """Dùng quy tắc ngưỡng thật; điểm tìm kiếm do từng test đặt."""
    llm = FakeLLM()
    monkeypatch.setattr(
        "app.services.ask_service.search_chunks", retrieval.search_chunks
    )
    monkeypatch.setattr("app.services.ask_service.build_llm_client", lambda: llm)
    return llm


def set_scores(monkeypatch, scores):
    candidates = [
        RetrievedChunk(f"fake-{i:04d}", "Tài liệu thử", i, f"Nội dung giả {i}.", score)
        for i, score in enumerate(scores, start=1)
    ]
    monkeypatch.setattr(
        "app.services.retrieval.search_with_scores", lambda question, top_k=3: candidates
    )


def test_top1_below_threshold_returns_no_information_without_llm(real_search, monkeypatch):
    set_scores(monkeypatch, [0.0999, 0.05])
    client = TestClient(app)

    response = client.post("/ask", json={"question": "Câu hỏi?", "request_id": "req-4"})

    assert response.status_code == 200
    assert_no_information(response.json(), "req-4")
    assert real_search.calls == []


def test_top1_exactly_at_threshold_is_sent_to_llm(real_search, monkeypatch):
    set_scores(monkeypatch, [0.10])
    client = TestClient(app)

    response = client.post("/ask", json={"question": "Câu hỏi?", "request_id": "req-5"})

    body = response.json()
    assert body["status"] == "answered"
    assert [source["chunk_id"] for source in body["sources"]] == ["fake-0001"]
    assert len(real_search.calls) == 1


def test_only_chunks_at_or_above_threshold_reach_llm_and_sources(real_search, monkeypatch):
    set_scores(monkeypatch, [0.30, 0.12, 0.09])
    client = TestClient(app)

    response = client.post("/ask", json={"question": "Câu hỏi?"})

    body = response.json()
    assert [source["chunk_id"] for source in body["sources"]] == ["fake-0001", "fake-0002"]
    _, user_prompt = real_search.calls[0]
    assert "Nội dung giả 1." in user_prompt
    assert "Nội dung giả 2." in user_prompt
    assert "Nội dung giả 3." not in user_prompt


def test_empty_chunks_table_returns_no_information(real_search, monkeypatch):
    monkeypatch.setattr(
        "app.services.retrieval.get_connection", lambda: FakeConnection(rows=[])
    )
    client = TestClient(app)

    response = client.post("/ask", json={"question": "Câu hỏi?", "request_id": "req-6"})

    assert_no_information(response.json(), "req-6")
    assert real_search.calls == []


# --- Ghi nhận và hợp đồng -----------------------------------------------------


def test_llm_refusal_is_recorded_as_no_information(real_search, monkeypatch):
    set_scores(monkeypatch, [0.30])
    real_search.answer = NO_INFORMATION_MARKER
    records = []
    monkeypatch.setattr(
        "app.routers.ask.record_ask",
        lambda request_id, question, status, answer: records.append(
            (request_id, status, answer)
        ),
    )
    client = TestClient(app)

    response = client.post("/ask", json={"question": "Câu hỏi?", "request_id": "req-7"})

    assert response.json()["status"] == "no_information"
    assert records == [("req-7", "no_information", NO_INFORMATION_ANSWER)]


def test_no_information_response_keeps_contract_fields(real_search, monkeypatch):
    set_scores(monkeypatch, [0.01])
    client = TestClient(app)

    response = client.post("/ask", json={"question": "Câu hỏi?"})

    assert set(response.json()) == {"status", "answer", "sources", "request_id"}