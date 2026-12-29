"""Kiểm thử prompt gửi LLM và nhận biết lời từ chối (NCL-01-CN-002-CV-01, NCL-01-CN-003)."""

import pytest

from app.llm.prompts import (
    NO_INFORMATION_ANSWER,
    NO_INFORMATION_MARKER,
    SYSTEM_PROMPT,
    build_user_prompt,
    format_chunks,
    is_no_information_reply,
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


def test_system_prompt_tells_llm_to_use_marker_when_no_information():
    assert NO_INFORMATION_MARKER in SYSTEM_PROMPT
    assert "TRỰC TIẾP" in SYSTEM_PROMPT
    assert "không liên quan" in SYSTEM_PROMPT


def test_no_information_answer_suggests_asking_mentor():
    assert "chưa tìm thấy thông tin" in NO_INFORMATION_ANSWER
    assert "mentor" in NO_INFORMATION_ANSWER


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


@pytest.mark.parametrize(
    "reply",
    [
        "KHONG_CO_THONG_TIN",
        "khong_co_thong_tin",
        "  KHONG_CO_THONG_TIN.  ",
        "`KHONG_CO_THONG_TIN`",
        "**KHONG_CO_THONG_TIN**",
        "KHONG_CO_THONG_TIN\nSổ tay không nói về việc này.",
        "Mình chưa tìm thấy thông tin này trong sổ tay thực tập hiện có.",
        NO_INFORMATION_ANSWER,
        "\"Mình chưa tìm thấy thông tin này trong sổ tay thực tập hiện có.\"",
        "Tôi không tìm thấy thông tin về vấn đề này.",
        "Theo sổ tay thực tập, không có thông tin về mức phụ cấp.",
        "Rất tiếc, sổ tay chưa có thông tin về nội dung bạn hỏi.",
        "Sổ tay không đề cập đến vấn đề này.",
        "Sổ tay chưa đề cập tới việc đó.",
    ],
)
def test_refusal_replies_are_detected(reply):
    assert is_no_information_reply(reply) is True


@pytest.mark.parametrize(
    "reply",
    [
        "Theo sổ tay thực tập, bạn gửi đơn xin nghỉ phép cho mentor trước hai ngày.",
        "Bạn gửi đơn trước hai ngày làm việc. Sổ tay chưa đề cập mẫu đơn cụ thể.",
        "Giờ làm việc từ 8 giờ đến 17 giờ. Sổ tay chưa có thông tin về giờ nghỉ trưa.",
        "Thực tập sinh cần có mặt đúng giờ và báo trước khi nghỉ.",
        "",
        "   ",
    ],
)
def test_real_answers_are_not_mistaken_for_refusal(reply):
    assert is_no_information_reply(reply) is False