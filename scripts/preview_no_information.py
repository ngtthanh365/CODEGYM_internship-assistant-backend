"""Xem trước quyết định "hỏi LLM hay từ chối" của hệ thống trên một file câu hỏi.

Chỉ chạy bước tìm kiếm trên DB thật (KHÔNG gọi LLM, không tốn quota). Dùng để
kiểm tra ngưỡng điểm trên bộ câu hỏi thật của Dev 4 (file CSV nằm trong data/,
không commit). Chỉ in mã câu và điểm, không in nội dung câu hỏi.

File CSV cần có cột `question` và (tùy chọn) cột `id` hoặc `question_id`:
    python -m scripts.preview_no_information --questions data/cau_hoi.csv
"""

import argparse
import csv
import sys

from app.errors import UpstreamUnavailableError
from app.services.retrieval import MIN_SCORE, filter_by_threshold, search_with_scores


def main() -> int:
    """In điểm cao nhất và quyết định cho từng câu, rồi in tổng kết."""
    parser = argparse.ArgumentParser(description="Xem trước quyết định từ chối")
    parser.add_argument("--questions", required=True, help="File CSV chứa cột question")
    args = parser.parse_args()

    with open(args.questions, "r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    asked_llm = 0
    refused = 0
    print(f"Ngưỡng hiện tại: MIN_SCORE = {MIN_SCORE:.2f} ({len(rows)} câu)\n")
    try:
        for index, row in enumerate(rows, start=1):
            question = (row.get("question") or "").strip()
            if not question:
                continue
            label = row.get("id") or row.get("question_id") or f"#{index}"
            candidates = search_with_scores(question)
            kept = filter_by_threshold(candidates)
            top_score = max((chunk.score for chunk in candidates), default=0.0)
            if kept:
                asked_llm += 1
                print(f"[{label}] top1={top_score:.4f} -> HỎI LLM ({len(kept)} đoạn)")
            else:
                refused += 1
                print(f"[{label}] top1={top_score:.4f} -> TỪ CHỐI (dưới ngưỡng)")
    except UpstreamUnavailableError as error:
        print(f"[FAIL] Không đọc được DB: {error}")
        return 1

    print(f"\nTổng kết: HỎI LLM = {asked_llm} | TỪ CHỐI = {refused}")
    return 0


if __name__ == "__main__":
    sys.exit(main())