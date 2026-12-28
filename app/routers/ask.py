"""Endpoint POST /ask."""

from fastapi import APIRouter, Request

from app.schemas import AskRequest, AskResponse
from app.services.ask_service import answer_question
from app.services.feedback_service import record_ask
from app.utils import generate_request_id

router = APIRouter()


@router.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest, request: Request) -> AskResponse:
    """Nhận câu hỏi của thực tập sinh và trả câu trả lời kèm nguồn."""
    request_id = (payload.request_id or "").strip() or generate_request_id()
    # Lưu lại để handler lỗi dùng đúng request_id này.
    request.state.request_id = request_id

    try:
        response = answer_question(payload.question, request_id)
    except Exception:
        # Ghi nhận lượt hỏi bị lỗi (để đối soát), rồi để handler lỗi trả 500/503.
        record_ask(request_id, payload.question, "error", None)
        raise

    record_ask(request_id, payload.question, response.status, response.answer)
    return response