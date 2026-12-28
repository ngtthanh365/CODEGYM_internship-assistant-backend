"""Ghi nhận lượt hỏi, lưu đánh giá và tính thống kê trên bảng `feedback`.

Quy ước dữ liệu (theo feedback_schema.sql của Dev 3):
- Mỗi lượt /ask trả lời xong được ghi 1 dòng (khóa duy nhất: request_id).
- rating: 1 = Hữu ích, 0 = Chưa hữu ích, NULL = chưa ai đánh giá.
- status: 'answered' / 'no_information' (đã phản hồi), 'error' (lượt bị lỗi).
- Thống kê chỉ tính các lượt đã phản hồi (answered + no_information).
"""

import logging
from typing import Any, Dict, List, Optional

import psycopg2

from app.db.connection import get_connection
from app.errors import (
    AlreadyRatedError,
    AnswerNotFoundError,
    UpstreamUnavailableError,
)

logger = logging.getLogger(__name__)

RATING_VALUES = {"helpful": 1, "not_helpful": 0}
COMPLETED_STATUSES = ["answered", "no_information"]
LIST_LIMIT = 20
DAYS_LIMIT = 30
TEXT_PREVIEW_LENGTH = 300
STATS_TIMEZONE = "Asia/Ho_Chi_Minh"

INSERT_ASK_SQL = """
INSERT INTO feedback (request_id, question, answer, status)
VALUES (%s, %s, %s, %s)
ON CONFLICT (request_id) DO NOTHING
"""

UPDATE_RATING_SQL = """
UPDATE feedback
SET rating = %s, updated_at = NOW()
WHERE request_id = %s
  AND rating IS NULL
  AND status = ANY(%s)
"""

SELECT_ONE_SQL = "SELECT status, rating FROM feedback WHERE request_id = %s"

COUNTS_SQL = """
SELECT
    COUNT(*) FILTER (WHERE status = 'answered'),
    COUNT(*) FILTER (WHERE status = 'no_information'),
    COUNT(*) FILTER (WHERE rating = 1),
    COUNT(*) FILTER (WHERE rating = 0)
FROM feedback
WHERE status = ANY(%s)
"""

BY_DAY_SQL = f"""
SELECT (created_at AT TIME ZONE '{STATS_TIMEZONE}')::date AS day, COUNT(*)
FROM feedback
WHERE status = ANY(%s)
GROUP BY day
ORDER BY day DESC
LIMIT %s
"""

NOT_HELPFUL_SQL = """
SELECT request_id, question, answer, created_at
FROM feedback
WHERE rating = 0 AND status = ANY(%s)
ORDER BY created_at DESC
LIMIT %s
"""

UNANSWERED_SQL = """
SELECT request_id, question, created_at
FROM feedback
WHERE status = 'no_information'
ORDER BY created_at DESC
LIMIT %s
"""


def _shorten(text: Optional[str]) -> str:
    """Cắt văn bản dài còn tối đa TEXT_PREVIEW_LENGTH ký tự để hiển thị gọn."""
    text = text or ""
    if len(text) <= TEXT_PREVIEW_LENGTH:
        return text
    return text[: TEXT_PREVIEW_LENGTH - 1].rstrip() + "…"


def record_ask(
    request_id: str, question: str, status: str, answer: Optional[str]
) -> None:
    """Ghi 1 dòng cho lượt hỏi vừa xử lý xong (để thống kê và để đánh giá sau).

    Chỉ ghi log khi lỗi, không bao giờ làm hỏng việc trả lời người dùng.
    Nếu request_id đã tồn tại thì bỏ qua, không ghi đè dòng cũ.
    """
    try:
        connection = get_connection()
    except UpstreamUnavailableError:
        logger.warning("Không ghi được lượt hỏi (không kết nối DB): %s", request_id)
        return

    try:
        with connection.cursor() as cursor:
            cursor.execute(INSERT_ASK_SQL, (request_id, question, answer, status))
        connection.commit()
    except psycopg2.Error as error:
        connection.rollback()
        logger.warning(
            "Không ghi được lượt hỏi %s: %s (pgcode=%s)",
            request_id,
            type(error).__name__,
            error.pgcode,
        )
    finally:
        connection.close()


def save_rating(request_id: str, rating: str) -> None:
    """Lưu đánh giá cho một câu trả lời, mỗi câu chỉ được đánh giá một lần.

    Ném AnswerNotFoundError (404), AlreadyRatedError (409) hoặc
    UpstreamUnavailableError (503).
    """
    rating_value = RATING_VALUES[rating]
    connection = get_connection()
    row = None
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                UPDATE_RATING_SQL, (rating_value, request_id, COMPLETED_STATUSES)
            )
            if cursor.rowcount == 1:
                connection.commit()
                return
            cursor.execute(SELECT_ONE_SQL, (request_id,))
            row = cursor.fetchone()
        connection.commit()
    except psycopg2.Error as error:
        connection.rollback()
        logger.error(
            "Không lưu được đánh giá: %s (pgcode=%s)",
            type(error).__name__,
            error.pgcode,
        )
        raise UpstreamUnavailableError("Không lưu được đánh giá") from None
    finally:
        connection.close()

    if row is None or row[0] not in COMPLETED_STATUSES:
        raise AnswerNotFoundError()
    raise AlreadyRatedError()


def get_usage_stats() -> Dict[str, Any]:
    """Tính số liệu sử dụng cho trang thống kê (GET /stats).

    Khi chưa có dữ liệu: mọi số là 0, helpful_rate là 0.0, các danh sách rỗng.
    helpful_rate = số "Hữu ích" / số lượt đã được đánh giá (0.0 nếu chưa có).
    """
    connection = get_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(COUNTS_SQL, (COMPLETED_STATUSES,))
            counts = cursor.fetchone() or (0, 0, 0, 0)
            cursor.execute(BY_DAY_SQL, (COMPLETED_STATUSES, DAYS_LIMIT))
            day_rows = cursor.fetchall()
            cursor.execute(NOT_HELPFUL_SQL, (COMPLETED_STATUSES, LIST_LIMIT))
            not_helpful_rows = cursor.fetchall()
            cursor.execute(UNANSWERED_SQL, (LIST_LIMIT,))
            unanswered_rows = cursor.fetchall()
    except psycopg2.Error as error:
        logger.error(
            "Không đọc được thống kê: %s (pgcode=%s)",
            type(error).__name__,
            error.pgcode,
        )
        raise UpstreamUnavailableError("Không đọc được thống kê") from None
    finally:
        connection.close()

    answered, no_information, helpful, not_helpful = (int(n) for n in counts)
    rated = helpful + not_helpful
    questions_by_day: List[Dict[str, Any]] = [
        {"date": day.isoformat(), "count": int(count)}
        for day, count in reversed(day_rows)
    ]
    return {
        "total_questions": answered + no_information,
        "answered_count": answered,
        "no_information_count": no_information,
        "rated_count": rated,
        "helpful_count": helpful,
        "not_helpful_count": not_helpful,
        "helpful_rate": round(helpful / rated, 4) if rated else 0.0,
        "questions_by_day": questions_by_day,
        "not_helpful_questions": [
            {
                "request_id": request_id,
                "question": _shorten(question),
                "answer": _shorten(answer),
                "created_at": created_at.isoformat(),
            }
            for request_id, question, answer, created_at in not_helpful_rows
        ],
        "unanswered_questions": [
            {
                "request_id": request_id,
                "question": _shorten(question),
                "created_at": created_at.isoformat(),
            }
            for request_id, question, created_at in unanswered_rows
        ],
    }