"""Nghiệp vụ trả lời câu hỏi: tìm đoạn sổ tay (TF-IDF) rồi nhờ LLM viết câu trả lời.

Luồng thật (NCL-04-CV-04): câu hỏi -> search_chunks -> answer_with_chunks.
"""

from typing import Optional, Sequence

from app.llm.client import LLMClient, build_llm_client
from app.llm.prompts import (
    NO_INFORMATION_ANSWER,
    SYSTEM_PROMPT,
    build_user_prompt,
)
from app.schemas import AskResponse, RetrievedChunk, SourceItem
from app.services.retrieval import search_chunks


def answer_question(question: str, request_id: str) -> AskResponse:
    """Trả lời câu hỏi bằng luồng thật: tìm đoạn trong sổ tay rồi gọi LLM.

    DB hoặc LLM lỗi sẽ ném UpstreamUnavailableError (API trả HTTP 503).
    """
    chunks = search_chunks(question)
    return answer_with_chunks(question, chunks, request_id)


def answer_with_chunks(
    question: str,
    chunks: Sequence[RetrievedChunk],
    request_id: str,
    llm_client: Optional[LLMClient] = None,
) -> AskResponse:
    """Nhờ LLM viết câu trả lời từ các đoạn đã tìm được, kèm nguồn.

    - Không có đoạn nào: trả no_information, không gọi LLM.
    - LLM từ chối: trả no_information, không gắn nguồn.
    - LLM lỗi: API trả HTTP 503.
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

    if answer.strip() == NO_INFORMATION_ANSWER:
        return AskResponse(
            status="no_information",
            answer=NO_INFORMATION_ANSWER,
            sources=[],
            request_id=request_id,
        )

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