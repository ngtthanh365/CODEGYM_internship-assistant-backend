"""Endpoint GET /stats: số liệu sử dụng cho trang thống kê."""

from fastapi import APIRouter

from app.schemas import StatsResponse
from app.services.feedback_service import get_usage_stats

router = APIRouter()


@router.get("/stats", response_model=StatsResponse)
def get_stats() -> StatsResponse:
    """Trả tổng lượt hỏi, tỷ lệ hữu ích, thống kê theo ngày và các câu cần xem lại."""
    return StatsResponse(**get_usage_stats())