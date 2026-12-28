"""Xử lý lỗi chung: không bao giờ để lộ stack trace hay khóa bí mật ra ngoài."""

import logging

from fastapi import Request
from fastapi.responses import JSONResponse

from app.utils import generate_request_id

logger = logging.getLogger(__name__)

INTERNAL_ERROR_MESSAGE = "Đã xảy ra lỗi hệ thống. Vui lòng thử lại."
UPSTREAM_UNAVAILABLE_MESSAGE = "Dịch vụ trả lời hiện tạm thời không khả dụng."


class UpstreamUnavailableError(Exception):
    """Dịch vụ phụ thuộc (LLM API, cơ sở dữ liệu) lỗi hoặc chưa sẵn sàng.

    Chỉ chứa mô tả ngắn để ghi log, tuyệt đối không đưa khóa API hay chuỗi
    kết nối vào đây.
    """


class ApiError(Exception):
    """Lỗi nghiệp vụ có mã HTTP và mã lỗi riêng, trả JSON đúng hợp đồng."""

    status_code = 400
    code = "BAD_REQUEST"
    message = "Yêu cầu không hợp lệ."


class AnswerNotFoundError(ApiError):
    """Không tìm thấy câu trả lời cần đánh giá (HTTP 404)."""

    status_code = 404
    code = "NOT_FOUND"
    message = "Không tìm thấy câu trả lời cần đánh giá."


class AlreadyRatedError(ApiError):
    """Câu trả lời này đã được đánh giá rồi (HTTP 409)."""

    status_code = 409
    code = "ALREADY_RATED"
    message = "Câu trả lời này đã được đánh giá."


def _get_request_id(request: Request) -> str:
    """Lấy request_id đã gán trong router, nếu chưa có thì tạo mới."""
    return getattr(request.state, "request_id", None) or generate_request_id()


async def unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Bắt mọi lỗi ngoài dự kiến và trả JSON 500 đúng hợp đồng.

    Chi tiết lỗi chỉ ghi vào log phía server, không gửi cho client.
    """
    request_id = _get_request_id(request)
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


async def upstream_unavailable_handler(
    request: Request, exc: UpstreamUnavailableError
) -> JSONResponse:
    """Trả JSON 503 đúng hợp đồng khi LLM API hoặc DB tạm thời không dùng được."""
    request_id = _get_request_id(request)
    logger.error("Dịch vụ phụ thuộc không khả dụng, request_id=%s: %s", request_id, exc)
    return JSONResponse(
        status_code=503,
        content={
            "detail": {
                "code": "UPSTREAM_UNAVAILABLE",
                "message": UPSTREAM_UNAVAILABLE_MESSAGE,
            },
            "request_id": request_id,
        },
    )


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    """Trả JSON lỗi nghiệp vụ (404, 409, ...) cùng dạng với lỗi 500 và 503."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": {"code": exc.code, "message": exc.message},
            "request_id": _get_request_id(request),
        },
    )