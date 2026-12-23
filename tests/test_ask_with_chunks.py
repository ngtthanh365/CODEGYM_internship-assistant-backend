"""Kiểm thử trả lời kèm nguồn (NCL-01-CN-002-CV-04).

Dùng đoạn tài liệu giả chọn sẵn (không phải nội dung sổ tay thật) và giả lập
trường hợp LLM API lỗi. Không test nào gọi API thật.
"""

import httpx
from fastapi.testclient import TestClient

from app.errors import UpstreamUnavailableError
from app.llm.client import GeminiClient
from app.llm.prompts import NO_INFORMATION_ANSWER
from app.main import app
from app.schemas import RetrievedChunk
from app.services.ask_service import answer_with_chunks

FAKE_KEY = "fake-key-do-not-use-123"
FAKE_CHUNKS = [
    RetrievedChunk(
        chunk_id="fake-0012",
        title="Tài liệu thử",
        page=12,
        content="Nội dung giả: gửi đơn trước hai ngày làm việc.",
        score=0.7432,
    ),
    RetrievedChunk(
        chunk_id="fake-0013",
        title="Tài liệu thử",
        page=13,
        content="Nội dung giả: mentor duyệt đơn.",
        score=0.41,
    ),
]


class FakeLLMClient:
    """LLM giả: trả câu cố định và ghi lại prompt đã nhận."""

    def __init__(self, answer: str = "Theo sổ tay thực tập, câu trả lời giả."):
        self.answer = answer
        self.calls = []

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        self.calls.append((system_prompt, user_prompt))
        return self.answer


def test_answer_with_chunks_returns_answer_with_sources():
    llm = FakeLLMClient()

    response = answer_with_chunks("Xin nghỉ phép?", FAKE_CHUNKS, "req-1", llm)

    assert response.status == "answered"
    assert response.answer == "Theo sổ tay thực tập, câu trả lời giả."
    assert response.request_id == "req-1"
    assert [(s.chunk_id, s.title, s.page, s.score) for s in response.sources] == [
        ("fake-0012", "Tài liệu thử", 12, 0.74),
        ("fake-0013", "Tài liệu thử", 13, 0.41),
    ]


def test_llm_receives_question_and_chunk_contents():
    llm = FakeLLMClient()

    answer_with_chunks("Xin nghỉ phép?", FAKE_CHUNKS, "req-1", llm)

    system_prompt, user_prompt = llm.calls[0]
    assert "Chỉ dùng thông tin có trong các đoạn" in system_prompt
    assert "Xin nghỉ phép?" in user_prompt
    assert "gửi đơn trước hai ngày làm việc" in user_prompt
    assert "mentor duyệt đơn" in user_prompt


def test_no_chunks_returns_no_information_without_calling_llm():
    llm = FakeLLMClient()

    response = answer_with_chunks("Câu hỏi lạc đề?", [], "req-2", llm)

    assert response.status == "no_information"
    assert response.answer == NO_INFORMATION_ANSWER
    assert response.sources == []
    assert llm.calls == []


def test_endpoint_returns_200_with_sources(monkeypatch):
    llm = FakeLLMClient()
    monkeypatch.setattr(
        "app.routers.ask.answer_question",
        lambda question, request_id: answer_with_chunks(
            question, FAKE_CHUNKS, request_id, llm
        ),
    )
    client = TestClient(app)

    response = client.post("/ask", json={"question": "Xin nghỉ phép?"})

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "answered"
    assert body["sources"][0]["page"] == 12
    assert set(body["sources"][0]) == {"chunk_id", "title", "page", "score"}


def test_endpoint_returns_503_when_llm_fails(monkeypatch):
    class FailingLLMClient:
        def generate(self, system_prompt: str, user_prompt: str) -> str:
            raise UpstreamUnavailableError("LLM giả lập bị lỗi")

    monkeypatch.setattr(
        "app.routers.ask.answer_question",
        lambda question, request_id: answer_with_chunks(
            question, FAKE_CHUNKS, request_id, FailingLLMClient()
        ),
    )
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post(
        "/ask", json={"question": "Xin nghỉ phép?", "request_id": "abc-123"}
    )

    assert response.status_code == 503
    body = response.json()
    assert body["detail"]["code"] == "UPSTREAM_UNAVAILABLE"
    assert body["request_id"] == "abc-123"
    assert "Traceback" not in response.text


def test_endpoint_returns_503_when_llm_http_500_and_hides_key(monkeypatch):
    real_client_with_fake_network = GeminiClient(
        api_key=FAKE_KEY,
        model="gemini-2.5-flash",
        transport=httpx.MockTransport(lambda request: httpx.Response(500)),
    )
    monkeypatch.setattr(
        "app.routers.ask.answer_question",
        lambda question, request_id: answer_with_chunks(
            question, FAKE_CHUNKS, request_id, real_client_with_fake_network
        ),
    )
    client = TestClient(app, raise_server_exceptions=False)

    response = client.post("/ask", json={"question": "Xin nghỉ phép?"})

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "UPSTREAM_UNAVAILABLE"
    assert FAKE_KEY not in response.text