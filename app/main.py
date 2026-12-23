"""Điểm khởi chạy của FastAPI: `uvicorn app.main:app --reload`."""

from fastapi import FastAPI

from app.errors import (
    UpstreamUnavailableError,
    unhandled_exception_handler,
    upstream_unavailable_handler,
)
from app.routers import ask

app = FastAPI(
    title="InternHub - Trợ lý hỏi đáp thực tập",
    version="0.1.0",
)

app.include_router(ask.router)
app.add_exception_handler(UpstreamUnavailableError, upstream_unavailable_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)