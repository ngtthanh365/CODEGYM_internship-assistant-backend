"""Endpoint POST /feedback: lưu đánh giá Hữu ích / Chưa hữu ích."""

from fastapi import APIRouter, Request

from app.schemas import FeedbackRequest, FeedbackResponse
from app.services.feedback_service import save_rating

router = APIRouter()


@router.post("/feedback", response_model=FeedbackResponse)
def submit_feedback(payload: FeedbackRequest, request: Request) -> FeedbackResponse:
    """Lưu đánh giá cho câu trả lời có request_id tương ứng (mỗi câu một lần)."""
    request.state.request_id = payload.request_id
    save_rating(payload.request_id, payload.rating)
    return FeedbackResponse(status="saved", request_id=payload.request_id)