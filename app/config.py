"""Đọc cấu hình từ biến môi trường (và file .env khi chạy trên máy cá nhân).

Khóa API và chuỗi kết nối DB chỉ được đọc từ môi trường, tuyệt đối không ghi
cứng trong mã nguồn.
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Chạy local: nạp file .env. Trên Render không có file này nên lệnh bị bỏ qua
# và các biến lấy từ phần Environment của dịch vụ. Không ghi đè biến đã có.
load_dotenv()

DEFAULT_LLM_PROVIDER = "gemini"
DEFAULT_LLM_MODEL = "gemini-2.5-flash"


@dataclass(frozen=True)
class Settings:
    """Cấu hình của backend (LLM và cơ sở dữ liệu)."""

    llm_provider: str
    llm_model: str
    llm_api_key: str
    database_url: str


def get_settings() -> Settings:
    """Đọc cấu hình mới nhất từ môi trường (gọi lại mỗi lần để dễ kiểm thử)."""
    return Settings(
        llm_provider=os.getenv("LLM_PROVIDER", DEFAULT_LLM_PROVIDER).strip().lower(),
        llm_model=os.getenv("LLM_MODEL", DEFAULT_LLM_MODEL).strip(),
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        database_url=os.getenv("DATABASE_URL", "").strip(),
    )