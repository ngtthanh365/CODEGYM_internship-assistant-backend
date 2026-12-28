"""Các schema cho API (đúng hợp đồng trong README)."""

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


class FeedbackRequest(BaseModel):
    """Đánh giá của người dùng cho một câu trả lời (POST /feedback)."""

    request_id: str
    rating: Literal["helpful", "not_helpful"]

    @field_validator("request_id")
    @classmethod
    def validate_request_id(cls, value: str) -> str:
        """Bỏ khoảng trắng hai đầu; request_id không được rỗng."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("request_id must not be empty")
        return cleaned


class FeedbackResponse(BaseModel):
    """Kết quả khi lưu đánh giá thành công (HTTP 200)."""

    status: Literal["saved"]
    request_id: str


class DailyCount(BaseModel):
    """Số lượt hỏi trong một ngày (theo múi giờ Việt Nam)."""

    date: str
    count: int


class NotHelpfulQuestion(BaseModel):
    """Một câu hỏi bị đánh giá "Chưa hữu ích"."""

    request_id: str
    question: str
    answer: str
    created_at: str


class UnansweredQuestion(BaseModel):
    """Một câu hỏi hệ thống chưa trả lời được (status no_information)."""

    request_id: str
    question: str
    created_at: str


class StatsResponse(BaseModel):
    """Số liệu sử dụng trả về cho trang thống kê (GET /stats)."""

    total_questions: int
    answered_count: int
    no_information_count: int
    rated_count: int
    helpful_count: int
    not_helpful_count: int
    helpful_rate: float
    questions_by_day: List[DailyCount]
    not_helpful_questions: List[NotHelpfulQuestion]
    unanswered_questions: List[UnansweredQuestion]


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