"""Gọi LLM API (NCL-01-CN-002-CV-02).

Hiện hỗ trợ Gemini qua REST. Khóa API đọc từ biến môi trường LLM_API_KEY,
được gửi qua header (không nằm trên URL) và không bao giờ được ghi vào log.
"""

import logging
from typing import Optional, Protocol

import httpx

from app.config import get_settings
from app.errors import UpstreamUnavailableError

logger = logging.getLogger(__name__)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
LLM_TIMEOUT_SECONDS = 30.0
LLM_TEMPERATURE = 0.2
LLM_MAX_OUTPUT_TOKENS = 2048


class LLMClient(Protocol):
    """Giao diện chung của mọi bộ gọi LLM để dễ thay thế khi kiểm thử."""

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Gửi prompt và trả về câu trả lời dạng văn bản."""


class GeminiClient:
    """Bộ gọi Gemini API. Mọi lỗi đều quy về UpstreamUnavailableError."""

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout_seconds: float = LLM_TIMEOUT_SECONDS,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._transport = transport  # chỉ dùng khi kiểm thử để giả lập mạng

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Gọi Gemini và trả về câu trả lời; lỗi thì ném UpstreamUnavailableError."""
        if not self._api_key or self._api_key == "replace-me":
            logger.error("LLM_API_KEY chưa được cấu hình")
            raise UpstreamUnavailableError("Thiếu cấu hình LLM_API_KEY")

        url = f"{GEMINI_BASE_URL}/models/{self._model}:generateContent"
        headers = {
            "x-goog-api-key": self._api_key,
            "Content-Type": "application/json",
        }
        body = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": LLM_TEMPERATURE,
                "maxOutputTokens": LLM_MAX_OUTPUT_TOKENS,
            },
        }

        try:
            with httpx.Client(
                timeout=self._timeout_seconds, transport=self._transport
            ) as http_client:
                response = http_client.post(url, headers=headers, json=body)
        except httpx.TransportError as error:
            # Chỉ ghi tên loại lỗi, không ghi thêm gì có thể chứa thông tin nhạy cảm.
            logger.error("Không gọi được LLM API: %s", type(error).__name__)
            raise UpstreamUnavailableError("Không kết nối được LLM API") from None

        if response.status_code != 200:
            logger.error("LLM API trả mã lỗi HTTP %s", response.status_code)
            raise UpstreamUnavailableError(
                f"LLM API trả mã lỗi {response.status_code}"
            )

        return self._extract_text(response)

    @staticmethod
    def _extract_text(response: httpx.Response) -> str:
        """Lấy phần văn bản trả lời từ JSON của Gemini."""
        try:
            parts = response.json()["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts).strip()
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            logger.error("Phản hồi của LLM API có định dạng không như mong đợi")
            raise UpstreamUnavailableError("Phản hồi LLM sai định dạng") from None

        if not text:
            logger.error("LLM API trả về câu trả lời rỗng")
            raise UpstreamUnavailableError("LLM trả về câu trả lời rỗng")
        return text


def build_llm_client() -> LLMClient:
    """Tạo bộ gọi LLM theo cấu hình môi trường (LLM_PROVIDER, LLM_MODEL, ...)."""
    settings = get_settings()
    if settings.llm_provider != "gemini":
        raise ValueError(f"LLM_PROVIDER chưa được hỗ trợ: {settings.llm_provider}")
    return GeminiClient(api_key=settings.llm_api_key, model=settings.llm_model)