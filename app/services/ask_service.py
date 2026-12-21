"""Nghiệp vụ trả lời câu hỏi.

Hiện tại (NCL-01-CN-001-CV-02) chỉ trả câu mẫu. Các task sau sẽ thay bằng
luồng thật: tìm đoạn bằng TF-IDF rồi gọi LLM.
"""

from app.schemas import AskResponse, SourceItem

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