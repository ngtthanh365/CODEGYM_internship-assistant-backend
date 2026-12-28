"""Xóa các dòng thử do smoke_test_feedback.py tạo ra trong bảng feedback.

Chỉ xóa dòng có câu hỏi bắt đầu bằng "[smoke-test]". Chạy ở thư mục gốc repo
Backend, đã bật môi trường ảo và có DATABASE_URL trong .env:
    python -m scripts.cleanup_smoke_data
"""

import sys

import psycopg2

from app.db.connection import get_connection
from app.errors import UpstreamUnavailableError

SMOKE_PREFIX = "[smoke-test]"


def main() -> int:
    """Xóa dòng thử và in số dòng đã xóa."""
    try:
        connection = get_connection()
    except UpstreamUnavailableError as error:
        print(f"[FAIL] Không kết nối được DB: {error}")
        return 1

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM feedback WHERE LEFT(question, %s) = %s",
                (len(SMOKE_PREFIX), SMOKE_PREFIX),
            )
            deleted = cursor.rowcount
        connection.commit()
    except psycopg2.Error as error:
        connection.rollback()
        print(f"[FAIL] Không xóa được: {type(error).__name__}")
        return 1
    finally:
        connection.close()

    print(f"[PASS] Đã xóa {deleted} dòng thử khỏi bảng feedback.")
    return 0


if __name__ == "__main__":
    sys.exit(main())