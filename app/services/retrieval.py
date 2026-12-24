"""Lớp keo giữa PostgreSQL và bộ tìm kiếm TF-IDF của Dev 4.

Nạp các đoạn sổ tay từ bảng `chunks`, giữ bộ tìm kiếm trong bộ nhớ một thời
gian ngắn (để không đọc DB mỗi câu hỏi) rồi trả về các đoạn liên quan nhất
dưới dạng `RetrievedChunk` cho bước gọi LLM.
"""

import logging
import threading
import time
from typing import List, Optional, Tuple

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
# Chỉ giữ các đoạn có độ tương đồng lớn hơn ngưỡng này. Ngưỡng chuẩn để quyết
# định `no_information` sẽ chỉnh ở Sprint 2 (NCL-01-CN-003).
MIN_SCORE = 0.0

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


def search_chunks(question: str, top_k: int = TOP_K) -> List[RetrievedChunk]:
    """Tìm tối đa top_k đoạn sổ tay liên quan nhất tới câu hỏi.

    Trả danh sách rỗng nếu không có đoạn nào liên quan. DB lỗi thì ném
    UpstreamUnavailableError.
    """
    retriever = _get_retriever()
    if retriever is None:
        return []

    results = retriever.search(question, top_k=top_k)
    return [
        RetrievedChunk(
            chunk_id=item["chunk_id"],
            title=item["title"],
            page=item["page"],
            content=item["content"],
            score=item["score"],
        )
        for item in results
        if item["score"] > MIN_SCORE
    ]