"""Nghiệp vụ trả lời câu hỏi.

- `answer_question`: hiện vẫn trả câu mẫu (NCL-01-CN-001-CV-02). Khi hàm tìm
  kiếm TF-IDF của Dev 4 sẵn sàng, bước ghép (NCL-04-CV-04) sẽ đổi hàm này để
  gọi `answer_with_chunks`.
- `answer_with_chunks`: ghép các đoạn sổ tay + LLM thành câu trả lời kèm nguồn
  (NCL-01-CN-002).
"""

from typing import Optional, Sequence

from app.llm.client import LLMClient, build_llm_client
from app.llm.prompts import (
    NO_INFORMATION_ANSWER,
    SYSTEM_PROMPT,
    build_user_prompt,
)
from app.schemas import AskResponse, RetrievedChunk, SourceItem

SAMPLE_ANSWER = (
    "Đây là câu trả lời mẫu từ API (chưa kết nối tìm kiếm và LLM). "
    "Giao diện có thể dùng câu này để kiểm tra luồng gọi POST /ask."
)


def answer_question(question: str, request_id: str) -> AskResponse:
    """Nhận câu hỏi đã hợp lệ và trả về câu trả lời mẫu đúng hợp đồng API.

    `question` chưa được dùng ở bước này, giữ lại để không đổi chữ ký hàm sau này.
    """
    return AskResponse(
        status="answered",
        answer=SAMPLE_ANSWER,
        sources=[
            SourceItem(
                chunk_id="sample-0001",
                title="Nguồn mẫu",
                page=1,
                score=0.74,
            )
        ],
        request_id=request_id,
    )


def answer_with_chunks(
    question: str,
    chunks: Sequence[RetrievedChunk],
    request_id: str,
    llm_client: Optional[LLMClient] = None,
) -> AskResponse:
    """Nhờ LLM viết câu trả lời ngắn từ các đoạn đã tìm được, kèm nguồn.

    - Không có đoạn nào: trả `no_information`, không gọi LLM.
    - LLM lỗi: ném UpstreamUnavailableError để API trả HTTP 503.
    """
    if not chunks:
        return AskResponse(
            status="no_information",
            answer=NO_INFORMATION_ANSWER,
            sources=[],
            request_id=request_id,
        )

    client = llm_client or build_llm_client()
    answer = client.generate(SYSTEM_PROMPT, build_user_prompt(question, chunks))
    sources = [
        SourceItem(
            chunk_id=chunk.chunk_id,
            title=chunk.title,
            page=chunk.page,
            score=round(chunk.score, 2),
        )
        for chunk in chunks
    ]
    return AskResponse(
        status="answered",
        answer=answer,
        sources=sources,
        request_id=request_id,
    )