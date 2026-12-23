"""Các schema cho API POST /ask (đúng hợp đồng trong README)."""

from dataclasses import dataclass
from typing import List, Literal, Optional

from pydantic import BaseModel, field_validator

QUESTION_MAX_LENGTH = 2000


class AskRequest(BaseModel):
    """Dữ liệu Frontend gửi lên: câu hỏi và mã truy vết (tùy chọn)."""

    question: str
    request_id: Optional[str] = None

    @field_validator("question")
    @classmethod
    def validate_question(cls, value: str) -> str:
        """Bỏ khoảng trắng hai đầu rồi kiểm tra độ dài trong khoảng 1-2000."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question must not be empty")
        if len(cleaned) > QUESTION_MAX_LENGTH:
            raise ValueError(
                f"Question must not exceed {QUESTION_MAX_LENGTH} characters"
            )
        return cleaned


class SourceItem(BaseModel):
    """Một nguồn trích dẫn: đoạn sổ tay mà câu trả lời dựa vào."""

    chunk_id: str
    title: str
    page: int
    score: float


class AskResponse(BaseModel):
    """Kết quả trả về cho Frontend khi trả lời thành công (HTTP 200)."""

    status: Literal["answered", "no_information"]
    answer: str
    sources: List[SourceItem]
    request_id: str


@dataclass(frozen=True)
class RetrievedChunk:
    """Một đoạn sổ tay do bước tìm kiếm TF-IDF trả về, dùng làm ngữ cảnh cho LLM.

    Các trường khớp với bảng `chunks` trong PostgreSQL, thêm `score` (độ tương đồng).
    """

    chunk_id: str
    title: str
    page: int
    content: str
    score: float = 0.0