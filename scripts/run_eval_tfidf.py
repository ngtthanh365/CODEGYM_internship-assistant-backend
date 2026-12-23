"""Script chấm thử TF-IDF trên bộ câu hỏi trong thư mục data/."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Any

from app.services.tfidf_search import (
    TOP_K,
    TfidfRetriever,
    load_chunks_from_csv,
    load_chunks_from_sql,
)


def load_questions(file_path: str | Path) -> list[dict[str, Any]]:
    """Đọc câu hỏi từ file .csv hoặc .xlsx (sheet 10_cau_thu_TFIDF)."""
    path = Path(file_path)
    if path.suffix.lower() == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    target = "10_cau_thu_TFIDF"
    sheet_name = target if target in wb.sheetnames else wb.sheetnames[0]
    rows = list(wb[sheet_name].iter_rows(values_only=True))
    wb.close()

    headers = [str(h).strip() for h in rows[0]]
    return [dict(zip(headers, row)) for row in rows[1:] if any(row)]


def main() -> None:
    """Chạy chấm điểm Top-1 và Top-K cho danh sách câu hỏi."""
    parser = argparse.ArgumentParser(
        description="Đánh giá TF-IDF trên bộ câu hỏi thử (local)."
    )
    parser.add_argument("--sql", type=str, help="File seed SQL trong data/")
    parser.add_argument("--csv", type=str, help="File chunks CSV trong data/")
    parser.add_argument(
        "--questions",
        type=str,
        required=True,
        help="File .xlsx hoặc .csv bộ câu hỏi thử",
    )
    parser.add_argument(
        "--top-k",
        type=int,
        default=TOP_K,
        help="Số đoạn trả về (mặc định: 3)",
    )
    args = parser.parse_args()

    if args.sql:
        chunks = load_chunks_from_sql(args.sql)
    elif args.csv:
        chunks = load_chunks_from_csv(args.csv)
    else:
        raise SystemExit("Cần truyền --sql hoặc --csv chứa dữ liệu chunks.")

    questions = load_questions(args.questions)
    retriever = TfidfRetriever(chunks)

    top1_hits = 0
    topk_hits = 0
    total = 0

    print(
        f"Nạp {len(chunks)} chunks | "
        f"Chạy {len(questions)} câu (Top {args.top_k}):\n"
    )
    for row in questions:
        qid = row.get("id") or row.get("question_id") or ""
        question = str(row.get("question") or "").strip()
        raw_expected = str(row.get("chunk_id") or "")
        expected_ids = {c.strip() for c in raw_expected.split(";") if c.strip()}
        if not question:
            continue

        total += 1
        results = retriever.search(question, top_k=args.top_k)
        found_ids = [r["chunk_id"] for r in results]
        top1_hits += int(bool(found_ids and found_ids[0] in expected_ids))
        topk_hits += int(bool(expected_ids.intersection(found_ids)))

        top_str = ", ".join(f"{r['chunk_id']} ({r['score']})" for r in results)
        status = "ĐÚNG" if expected_ids.intersection(found_ids) else "SAI"
        exp_str = ",".join(sorted(expected_ids))
        print(f"[{qid}] {status} | exp={exp_str} | top{args.top_k}: {top_str}")

    print(
        f"\nTổng kết: Top-1 = {top1_hits}/{total} | "
        f"Top-{args.top_k} = {topk_hits}/{total}"
    )


if __name__ == "__main__":
    main()