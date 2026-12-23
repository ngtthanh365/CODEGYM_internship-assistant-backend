"""Thử gọi LLM thật bằng khóa trong .env (NCL-01-CN-002-CV-02).

Dùng đoạn tài liệu GIẢ, không dùng nội dung sổ tay thật. Chạy ở thư mục gốc
repo Backend, sau khi đã bật môi trường ảo và điền LLM_API_KEY vào .env:
    python -m scripts.try_llm_answer
"""

from app.errors import UpstreamUnavailableError
from app.schemas import RetrievedChunk
from app.services.ask_service import answer_with_chunks

SAMPLE_CHUNKS = [
    RetrievedChunk(
        chunk_id="demo-0001",
        title="Tài liệu thử",
        page=1,
        content=(
            "Nội dung giả để thử: thực tập sinh gửi đơn xin nghỉ phép cho mentor "
            "trước ít nhất hai ngày làm việc. Mentor sẽ phản hồi trong ngày."
        ),
        score=0.8,
    )
]


def main() -> None:
    """Gửi một câu hỏi thử và in câu trả lời kèm nguồn (không in khóa API)."""
    try:
        response = answer_with_chunks(
            "Muốn xin nghỉ phép thì cần làm gì?", SAMPLE_CHUNKS, "try-llm-1"
        )
    except UpstreamUnavailableError as error:
        print(f"LLM chưa dùng được: {error}")
        return

    print(f"Trạng thái: {response.status}")
    print(f"Câu trả lời: {response.answer}")
    for source in response.sources:
        print(f"Nguồn: {source.title}, trang {source.page} (score {source.score})")


if __name__ == "__main__":
    main()