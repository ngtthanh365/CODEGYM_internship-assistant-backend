"""Kiểm tra kết nối PostgreSQL và số đoạn sổ tay đã nạp (không in nội dung sổ tay).

Chạy ở thư mục gốc repo Backend, sau khi đã bật môi trường ảo và điền
DATABASE_URL vào .env:
    python -m scripts.check_db_connection
"""

import sys

import psycopg2

from app.db.connection import get_connection
from app.errors import UpstreamUnavailableError

MIN_CHUNKS_SPRINT_1 = 30


def main() -> int:
    """In số đoạn trong bảng chunks; mã thoát 0 nếu kết nối được và đủ số đoạn."""
    try:
        connection = get_connection()
    except UpstreamUnavailableError as error:
        print(f"[FAIL] Không kết nối được DB: {error}")
        return 1

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*), COUNT(DISTINCT page) FROM chunks;")
            total, distinct_pages = cursor.fetchone()
    except psycopg2.Error as error:
        print(f"[FAIL] Không đọc được bảng chunks: {type(error).__name__}")
        return 1
    finally:
        connection.close()

    print(f"[PASS] Kết nối DB thành công. Bảng chunks có {total} đoạn "
          f"({distinct_pages} trang khác nhau).")
    if total < MIN_CHUNKS_SPRINT_1:
        print(f"[CHƯA ĐẠT] Sprint 1 cần ít nhất {MIN_CHUNKS_SPRINT_1} đoạn.")
        return 1
    print(f"[ĐẠT] Đủ từ {MIN_CHUNKS_SPRINT_1} đoạn trở lên.")
    return 0


if __name__ == "__main__":
    sys.exit(main())