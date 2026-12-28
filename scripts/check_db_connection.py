"""Kiểm tra kết nối PostgreSQL, số đoạn sổ tay và bảng feedback (không in nội dung).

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
    """In số đoạn trong bảng chunks và tình trạng bảng feedback; 0 nếu đều ổn."""
    try:
        connection = get_connection()
    except UpstreamUnavailableError as error:
        print(f"[FAIL] Không kết nối được DB: {error}")
        return 1

    exit_code = 0
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*), COUNT(DISTINCT page) FROM chunks;")
            total, distinct_pages = cursor.fetchone()
            cursor.execute("SELECT to_regclass('public.feedback');")
            feedback_table = cursor.fetchone()[0]
            feedback_rows = None
            if feedback_table is not None:
                cursor.execute("SELECT COUNT(*) FROM feedback;")
                feedback_rows = cursor.fetchone()[0]
    except psycopg2.Error as error:
        print(f"[FAIL] Không đọc được DB: {type(error).__name__}")
        return 1
    finally:
        connection.close()

    print(
        f"[PASS] Kết nối DB thành công. Bảng chunks có {total} đoạn "
        f"({distinct_pages} trang khác nhau)."
    )
    if total < MIN_CHUNKS_SPRINT_1:
        print(f"[CHƯA ĐẠT] Cần ít nhất {MIN_CHUNKS_SPRINT_1} đoạn trong bảng chunks.")
        exit_code = 1

    if feedback_table is None:
        print("[FAIL] Chưa có bảng feedback (nhờ Dev 3 chạy feedback_schema.sql).")
        exit_code = 1
    else:
        print(f"[PASS] Bảng feedback đã có, hiện {feedback_rows} dòng.")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())