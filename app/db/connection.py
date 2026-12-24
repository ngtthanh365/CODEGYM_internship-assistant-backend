import logging

import psycopg2  

from app.config import get_settings
from app.errors import UpstreamUnavailableError

logger = logging.getLogger(__name__)

CONNECT_TIMEOUT_SECONDS = 10
# Giá trị mẫu trong .env.example, nghĩa là chưa điền chuỗi kết nối thật.
PLACEHOLDER_MARKER = "USER:PASSWORD"


def get_connection():
    """Mở một kết nối PostgreSQL mới; người gọi phải tự gọi `.close()` sau khi dùng.

    Lỗi cấu hình hoặc không kết nối được sẽ ném UpstreamUnavailableError
    (API trả HTTP 503, không lộ chi tiết).
    """
    database_url = get_settings().database_url
    if not database_url or PLACEHOLDER_MARKER in database_url:
        logger.error("DATABASE_URL chưa được cấu hình")
        raise UpstreamUnavailableError("Thiếu cấu hình DATABASE_URL")

    try:
        return psycopg2.connect(database_url, connect_timeout=CONNECT_TIMEOUT_SECONDS)
    except psycopg2.Error as error:
        # Chỉ ghi tên loại lỗi, không ghi nội dung có thể chứa thông tin kết nối.
        logger.error("Không kết nối được PostgreSQL: %s", type(error).__name__)
        raise UpstreamUnavailableError("Không kết nối được cơ sở dữ liệu") from None