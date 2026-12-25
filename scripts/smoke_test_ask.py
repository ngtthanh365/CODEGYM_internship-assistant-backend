"""Kiểm thử nhanh POST /ask trên server đang chạy (NCL-01-CN-001-CV-04).

Chạy 3 kịch bản theo backlog: câu hợp lệ, câu trống, và API tắt.

Cách dùng (đứng ở thư mục gốc repo Backend, đã bật môi trường ảo):
    python scripts/smoke_test_ask.py                       # thử server local
    python scripts/smoke_test_ask.py --base-url https://internhub-qa-backend.onrender.com
"""

import argparse
import socket
import sys
from typing import Callable, List, Tuple

import httpx

DEFAULT_BASE_URL = "http://localhost:8000"
# Render gói miễn phí có thể mất khoảng 60 giây để "thức dậy" ở lần gọi đầu.
REQUEST_TIMEOUT_SECONDS = 90.0
EXPECTED_STATUSES = ("answered", "no_information")

CheckResult = Tuple[bool, str]


def check_valid_question(base_url: str) -> CheckResult:
    """Gửi câu hỏi hợp lệ, mong nhận HTTP 200 đúng hợp đồng."""
    payload = {"question": "Xin nghỉ phép thế nào?", "request_id": "smoke-test-1"}
    try:
        response = httpx.post(
            f"{base_url}/ask", json=payload, timeout=REQUEST_TIMEOUT_SECONDS
        )
    except httpx.TransportError as error:
        return False, f"Không kết nối được tới server (đã chạy chưa?): {error}"

    if response.status_code != 200:
        return False, f"Mong đợi HTTP 200 nhưng nhận {response.status_code}"
    body = response.json()
    missing_keys = {"status", "answer", "sources", "request_id"} - set(body)
    if missing_keys:
        return False, f"Response thiếu trường: {sorted(missing_keys)}"
    if body["status"] not in EXPECTED_STATUSES:
        return False, f"status không hợp lệ: {body['status']}"
    if body["request_id"] != "smoke-test-1":
        return False, "request_id trả về không khớp với request_id đã gửi"
    return True, f"HTTP 200, status={body['status']}"


def check_empty_question(base_url: str) -> CheckResult:
    """Gửi câu hỏi chỉ có khoảng trắng, mong nhận HTTP 422."""
    try:
        response = httpx.post(
            f"{base_url}/ask",
            json={"question": "   "},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except httpx.TransportError as error:
        return False, f"Không kết nối được tới server (đã chạy chưa?): {error}"

    if response.status_code != 422:
        return False, f"Mong đợi HTTP 422 nhưng nhận {response.status_code}"
    location = response.json()["detail"][0]["loc"]
    if location != ["body", "question"]:
        return False, f"Lỗi 422 không chỉ đúng trường question: {location}"
    return True, "HTTP 422, lỗi chỉ đúng trường question"


def check_api_down(_base_url: str) -> CheckResult:
    """Gọi vào một cổng không có server nào lắng nghe để giả lập API tắt.

    Mong đợi client nhận lỗi kết nối. Giao diện (Dev 2) phải bắt lỗi này và
    hiện thông báo thân thiện thay vì vỡ trang.
    """
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        free_port = sock.getsockname()[1]
    # Socket đã đóng nên không còn ai lắng nghe ở cổng này.
    try:
        httpx.post(
            f"http://127.0.0.1:{free_port}/ask",
            json={"question": "Xin chào"},
            timeout=5.0,
        )
    except httpx.ConnectError:
        return True, "Client nhận lỗi kết nối (ConnectError) như mong đợi"
    return False, "Mong đợi lỗi kết nối nhưng vẫn nhận được response"


def main() -> int:
    """Chạy cả 3 kịch bản, in kết quả; trả mã thoát 0 nếu tất cả đều đạt."""
    parser = argparse.ArgumentParser(description="Kiểm thử nhanh POST /ask")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"Địa chỉ Backend (mặc định: {DEFAULT_BASE_URL})",
    )
    args = parser.parse_args()
    base_url = args.base_url.rstrip("/")

    checks: List[Tuple[str, Callable[[str], CheckResult]]] = [
        ("1. Câu hỏi hợp lệ", check_valid_question),
        ("2. Câu hỏi trống", check_empty_question),
        ("3. API tắt", check_api_down),
    ]

    print(f"Kiểm thử POST /ask tại: {base_url}")
    all_passed = True
    for name, check in checks:
        passed, detail = check(base_url)
        all_passed = all_passed and passed
        print(f"[{'PASS' if passed else 'FAIL'}] {name}: {detail}")

    print("KẾT QUẢ: ĐẠT CẢ 3 KỊCH BẢN" if all_passed else "KẾT QUẢ: CÓ KỊCH BẢN LỖI")
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())