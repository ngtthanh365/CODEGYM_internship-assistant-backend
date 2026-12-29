"""Nghiệp vụ trả lời câu hỏi: tìm đoạn sổ tay (TF-IDF) rồi nhờ LLM viết câu trả lời.

Luồng thật: câu hỏi -> `search_chunks` -> `answer_with_chunks`.
Có 2 trường hợp trả `no_information` (không bịa nguồn):
1. Không đoạn nào đạt ngưỡng điểm (hoặc bảng rỗng): không gọi LLM.
2. LLM tự từ chối vì các đoạn không đủ thông tin: chuẩn hóa lại thành
   `no_information`, `sources = []`.
"""

import logging
from typing import Optional, Sequence

from app.llm.client import LLMClient, build_llm_client
from app.llm.prompts import (
    NO_INFORMATION_ANSWER,
    SYSTEM_PROMPT,
    build_user_prompt,
    is_no_information_reply,
)
from app.schemas import AskResponse, RetrievedChunk, SourceItem
from app.services.retrieval import search_chunks

logger = logging.getLogger(__name__)


def answer_question(question: str, request_id: str) -> AskResponse:
    """Trả lời câu hỏi bằng luồng thật: tìm đoạn trong sổ tay rồi gọi LLM.

    DB hoặc LLM lỗi sẽ ném UpstreamUnavailableError (API trả HTTP 503).
    """
    chunks = search_chunks(question)
    return answer_with_chunks(question, chunks, request_id)


def build_no_information_response(request_id: str) -> AskResponse:
    """Tạo response `no_information`: câu trả lời chuẩn kèm gợi ý hỏi mentor."""
    return AskResponse(
        status="no_information",
        answer=NO_INFORMATION_ANSWER,
        sources=[],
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
    - LLM từ chối (sổ tay không đủ thông tin): trả `no_information`, không nguồn.
    - LLM lỗi: ném UpstreamUnavailableError để API trả HTTP 503.
    """
    if not chunks:
        return build_no_information_response(request_id)

    client = llm_client or build_llm_client()
    answer = client.generate(SYSTEM_PROMPT, build_user_prompt(question, chunks))
    if is_no_information_reply(answer):
        logger.info("LLM từ chối vì không đủ thông tin, request_id=%s", request_id)
        return build_no_information_response(request_id)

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