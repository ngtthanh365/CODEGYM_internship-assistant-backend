"""Xử lý lỗi chung: không bao giờ để lộ stack trace hay khóa bí mật ra ngoài."""

import logging

from fastapi import Request
from fastapi.responses import JSONResponse

from app.utils import generate_request_id

logger = logging.getLogger(__name__)

INTERNAL_ERROR_MESSAGE = "Đã xảy ra lỗi hệ thống. Vui lòng thử lại."


async def unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Bắt mọi lỗi ngoài dự kiến và trả JSON 500 đúng hợp đồng.

    Chi tiết lỗi chỉ ghi vào log phía server, không gửi cho client.
    """
    request_id = getattr(request.state, "request_id", None) or generate_request_id()
    logger.error("Lỗi không mong đợi, request_id=%s", request_id, exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={
            "detail": {
                "code": "INTERNAL_ERROR",
                "message": INTERNAL_ERROR_MESSAGE,
            },
            "request_id": request_id,
        },
    )