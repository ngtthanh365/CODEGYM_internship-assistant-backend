"""Kiểm thử prompt gửi LLM (NCL-01-CN-002-CV-01)."""

from app.llm.prompts import (
    NO_INFORMATION_ANSWER,
    SYSTEM_PROMPT,
    build_user_prompt,
    format_chunks,
)
from app.schemas import RetrievedChunk

# Dữ liệu giả để thử, KHÔNG phải nội dung sổ tay thật.
FAKE_CHUNKS = [
    RetrievedChunk(
        chunk_id="fake-0001",
        title="Tài liệu thử A",
        page=3,
        content="Nội dung giả số một.",
        score=0.9,
    ),
    RetrievedChunk(
        chunk_id="fake-0002",
        title="Tài liệu thử B",
        page=7,
        content="Nội dung giả số hai.",
        score=0.5,
    ),
]


def test_system_prompt_contains_required_rules():
    assert "ngắn gọn" in SYSTEM_PROMPT
    assert "Chỉ dùng thông tin có trong các đoạn" in SYSTEM_PROMPT
    assert "không tự bịa" in SYSTEM_PROMPT
    assert "thông tin cá nhân" in SYSTEM_PROMPT
    assert NO_INFORMATION_ANSWER in SYSTEM_PROMPT


def test_format_chunks_numbers_each_chunk_with_title_and_page():
    text = format_chunks(FAKE_CHUNKS)

    assert "[Đoạn 1 | Tài liệu thử A | trang 3]" in text
    assert "[Đoạn 2 | Tài liệu thử B | trang 7]" in text
    assert "Nội dung giả số một." in text
    assert "Nội dung giả số hai." in text


def test_user_prompt_contains_question_and_all_chunks():
    prompt = build_user_prompt("  Giờ làm việc thế nào?  ", FAKE_CHUNKS)

    assert "<cau_hoi>\nGiờ làm việc thế nào?\n</cau_hoi>" in prompt
    assert prompt.index("<doan_so_tay>") < prompt.index("<cau_hoi>")
    assert "Nội dung giả số một." in prompt
    assert "Nội dung giả số hai." in prompt


def test_prompts_do_not_contain_api_key_placeholder():
    prompt = build_user_prompt("Câu hỏi?", FAKE_CHUNKS)

    assert "LLM_API_KEY" not in SYSTEM_PROMPT
    assert "LLM_API_KEY" not in prompt