"""Điểm khởi chạy của FastAPI: `uvicorn app.main:app --reload`."""

from fastapi import FastAPI

from app.errors import (
    ApiError,
    UpstreamUnavailableError,
    api_error_handler,
    unhandled_exception_handler,
    upstream_unavailable_handler,
)
from app.routers import ask, feedback, stats

app = FastAPI(
    title="InternHub - Trợ lý hỏi đáp thực tập",
    version="0.2.0",
)

app.include_router(ask.router)
app.include_router(feedback.router)
app.include_router(stats.router)
app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(UpstreamUnavailableError, upstream_unavailable_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)