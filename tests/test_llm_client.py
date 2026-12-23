"""Kiểm thử phần gọi LLM (NCL-01-CN-002-CV-02), dùng mạng giả, không gọi API thật."""

import json
import logging

import httpx
import pytest

from app.config import get_settings
from app.errors import UpstreamUnavailableError
from app.llm.client import GeminiClient, build_llm_client

FAKE_KEY = "fake-key-do-not-use-123"
SUCCESS_BODY = {
    "candidates": [{"content": {"parts": [{"text": "Theo sổ tay, câu trả lời mẫu."}]}}]
}


def make_client(handler, api_key: str = FAKE_KEY) -> GeminiClient:
    """Tạo GeminiClient dùng mạng giả với hàm xử lý `handler`."""
    return GeminiClient(
        api_key=api_key,
        model="gemini-2.5-flash",
        transport=httpx.MockTransport(handler),
    )


def test_generate_returns_text_and_sends_expected_request():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["request"] = request
        return httpx.Response(200, json=SUCCESS_BODY)

    client = make_client(handler)

    answer = client.generate("HƯỚNG DẪN HỆ THỐNG", "NỘI DUNG NGƯỜI DÙNG")

    request = captured["request"]
    body = json.loads(request.content)
    assert answer == "Theo sổ tay, câu trả lời mẫu."
    assert request.url.path.endswith("/models/gemini-2.5-flash:generateContent")
    assert request.headers["x-goog-api-key"] == FAKE_KEY
    assert FAKE_KEY not in str(request.url)  # khóa không nằm trên URL
    assert body["system_instruction"]["parts"][0]["text"] == "HƯỚNG DẪN HỆ THỐNG"
    assert body["contents"][0]["parts"][0]["text"] == "NỘI DUNG NGƯỜI DÙNG"


def test_generate_joins_multiple_text_parts():
    body = {"candidates": [{"content": {"parts": [{"text": "Một. "}, {"text": "Hai."}]}}]}
    client = make_client(lambda request: httpx.Response(200, json=body))

    assert client.generate("s", "u") == "Một. Hai."


@pytest.mark.parametrize("status_code", [400, 403, 429, 500, 503])
def test_http_error_raises_upstream_unavailable(status_code):
    client = make_client(lambda request: httpx.Response(status_code, text="loi"))

    with pytest.raises(UpstreamUnavailableError):
        client.generate("s", "u")


def test_network_error_raises_upstream_unavailable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timeout", request=request)

    client = make_client(handler)

    with pytest.raises(UpstreamUnavailableError):
        client.generate("s", "u")


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="khong phai json"),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"candidates": []}),
        httpx.Response(200, json={"candidates": [{"finishReason": "SAFETY"}]}),
        httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": "   "}]}}]}
        ),
    ],
)
def test_malformed_or_empty_response_raises_upstream_unavailable(response):
    client = make_client(lambda request: response)

    with pytest.raises(UpstreamUnavailableError):
        client.generate("s", "u")


@pytest.mark.parametrize("api_key", ["", "replace-me"])
def test_missing_api_key_raises_without_calling_network(api_key):
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("Không được gọi mạng khi thiếu khóa API")

    client = make_client(handler, api_key=api_key)

    with pytest.raises(UpstreamUnavailableError):
        client.generate("s", "u")


def test_api_key_never_appears_in_error_or_logs(caplog):
    client = make_client(lambda request: httpx.Response(500, text="loi"))

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(UpstreamUnavailableError) as error_info:
            client.generate("s", "u")

    assert FAKE_KEY not in str(error_info.value)
    assert FAKE_KEY not in caplog.text


def test_build_llm_client_reads_settings_from_environment(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("LLM_API_KEY", FAKE_KEY)

    settings = get_settings()
    client = build_llm_client()

    assert settings.llm_api_key == FAKE_KEY
    assert isinstance(client, GeminiClient)


def test_build_llm_client_rejects_unsupported_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "khong-co")

    with pytest.raises(ValueError):
        build_llm_client()