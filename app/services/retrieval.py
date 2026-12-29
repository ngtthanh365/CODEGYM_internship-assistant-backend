"""Lớp keo giữa PostgreSQL và bộ tìm kiếm TF-IDF của Dev 4.

Nạp các đoạn sổ tay từ bảng `chunks`, giữ bộ tìm kiếm trong bộ nhớ một thời
gian ngắn (để không đọc DB mỗi câu hỏi) rồi trả về các đoạn liên quan nhất
dưới dạng `RetrievedChunk` cho bước gọi LLM.

Quy tắc "không có thông tin" (NCL-01-CN-003, ngưỡng do Dev 4 đo và chốt):
- Điểm cao nhất (top-1) < MIN_SCORE: không trả đoạn nào -> /ask trả ngay
  `no_information`, không gọi LLM.
- Điểm cao nhất >= MIN_SCORE: chỉ giữ các đoạn có điểm >= MIN_SCORE (tối đa 3).
"""

import logging
import threading
import time
from typing import List, Optional, Sequence, Tuple

import psycopg2

from app.db.connection import get_connection
from app.errors import UpstreamUnavailableError
from app.schemas import RetrievedChunk
from app.services.tfidf_search import (
    TOP_K,
    TfidfRetriever,
    load_chunks_from_postgres,
)

logger = logging.getLogger(__name__)

# Sau khoảng thời gian này, lần hỏi kế tiếp sẽ đọc lại DB (để nhận dữ liệu mới
# khi Dev 3 nạp lại sổ tay mà không cần khởi động lại server).
CACHE_TTL_SECONDS = 300.0
# Ngưỡng điểm TF-IDF để coi là "có thông tin". Chốt từ kết quả đo trên 25 câu
# chuẩn: không từ chối nhầm câu có đáp án và giữ được đoạn đúng ở hạng 2-3.
# Muốn đổi ngưỡng phải đo lại bằng bộ câu hỏi chuẩn và ghi lý do vào README.
MIN_SCORE = 0.10

_cache_lock = threading.Lock()
# (bộ tìm kiếm hoặc None nếu bảng rỗng, thời điểm nạp)
_cache: Optional[Tuple[Optional[TfidfRetriever], float]] = None


def reset_retriever_cache() -> None:
    """Xóa bộ nhớ đệm, buộc lần tìm kiếm tới đọc lại DB (dùng khi kiểm thử)."""
    global _cache
    with _cache_lock:
        _cache = None


def _load_retriever() -> Optional[TfidfRetriever]:
    """Đọc toàn bộ chunks từ DB và dựng bộ tìm kiếm; bảng rỗng thì trả None."""
    connection = get_connection()
    try:
        chunks = load_chunks_from_postgres(connection)
    except psycopg2.Error as error:
        logger.error(
            "Không đọc được bảng chunks: %s (pgcode=%s)",
            type(error).__name__,
            error.pgcode,
        )
        raise UpstreamUnavailableError("Không đọc được dữ liệu sổ tay") from None
    finally:
        connection.close()

    if not chunks:
        logger.warning("Bảng chunks đang trống, mọi câu hỏi sẽ không có thông tin")
        return None
    return TfidfRetriever(chunks)


def _get_retriever() -> Optional[TfidfRetriever]:
    """Lấy bộ tìm kiếm từ bộ nhớ đệm, đọc lại DB khi đệm hết hạn."""
    global _cache
    with _cache_lock:
        now = time.monotonic()
        if _cache is not None and now - _cache[1] < CACHE_TTL_SECONDS:
            return _cache[0]
        retriever = _load_retriever()
        _cache = (retriever, now)
        return retriever


def search_with_scores(question: str, top_k: int = TOP_K) -> List[RetrievedChunk]:
    """Tìm tối đa top_k đoạn gần nhất, KHÔNG lọc theo ngưỡng (kể cả điểm thấp).

    Dùng để quan sát điểm khi chọn ngưỡng; luồng trả lời dùng `search_chunks`.
    DB lỗi thì ném UpstreamUnavailableError.
    """
    retriever = _get_retriever()
    if retriever is None:
        return []

    return [
        RetrievedChunk(
            chunk_id=item["chunk_id"],
            title=item["title"],
            page=item["page"],
            content=item["content"],
            score=item["score"],
        )
        for item in retriever.search(question, top_k=top_k)
    ]


def filter_by_threshold(
    chunks: Sequence[RetrievedChunk], min_score: Optional[float] = None
) -> List[RetrievedChunk]:
    """Áp quy tắc ngưỡng: top-1 dưới ngưỡng thì bỏ hết, ngược lại giữ đoạn >= ngưỡng."""
    threshold = MIN_SCORE if min_score is None else min_score
    if not chunks or max(chunk.score for chunk in chunks) < threshold:
        return []
    return [chunk for chunk in chunks if chunk.score >= threshold]


def search_chunks(question: str, top_k: int = TOP_K) -> List[RetrievedChunk]:
    """Tìm các đoạn sổ tay đủ liên quan tới câu hỏi (điểm >= MIN_SCORE).

    Trả danh sách rỗng nghĩa là "không có thông tin". DB lỗi thì ném
    UpstreamUnavailableError.
    """
    candidates = search_with_scores(question, top_k=top_k)
    kept = filter_by_threshold(candidates)
    if candidates and not kept:
        # Chỉ ghi điểm số, không ghi nội dung câu hỏi (tránh lộ dữ liệu người dùng).
        logger.info(
            "Điểm cao nhất %.4f thấp hơn ngưỡng %.2f, trả về không có thông tin",
            max(chunk.score for chunk in candidates),
            MIN_SCORE,
        )
    return kept