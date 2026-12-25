"""Endpoint POST /ask."""

from fastapi import APIRouter, Request

from app.schemas import AskRequest, AskResponse
from app.services.ask_service import answer_question
from app.utils import generate_request_id

router = APIRouter()


@router.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest, request: Request) -> AskResponse:
    """Nhận câu hỏi của thực tập sinh và trả câu trả lời kèm nguồn."""
    request_id = (payload.request_id or "").strip() or generate_request_id()
    # Lưu lại để handler lỗi 500 dùng đúng request_id này.
    request.state.request_id = request_id
    return answer_question(payload.question, request_id)