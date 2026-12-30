"""Đo tỷ lệ đúng trên bộ 50 câu (so sánh ngưỡng TF-IDF và gọi POST /ask)."""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

VALID_P2_LABELS = {"ĐÚNG", "MỘT PHẦN", "SAI", "ERROR"}


def _import_openpyxl():
    try:
        import openpyxl

        return openpyxl
    except ImportError as exc:
        raise SystemExit("Thiếu openpyxl. Cài bằng: pip install openpyxl") from exc


def parse_expected_chunks(raw_value: Any) -> List[str]:
    if raw_value is None:
        return []
    text = str(raw_value).strip()
    if not text or text.lower() == "nan":
        return []
    return [part.strip() for part in text.split(";") if part.strip()]


def load_questions_from_excel(
    excel_path: Path, sheet_name: Optional[str] = None
) -> List[Dict[str, Any]]:
    if not excel_path.exists():
        raise FileNotFoundError(f"Không tìm thấy file Excel: {excel_path}")

    openpyxl = _import_openpyxl()
    wb = openpyxl.load_workbook(excel_path, data_only=True)
    ws = None
    if sheet_name:
        if sheet_name not in wb.sheetnames:
            raise ValueError(f"Không có sheet '{sheet_name}' trong {wb.sheetnames}")
        ws = wb[sheet_name]
    else:
        for name in wb.sheetnames:
            candidate = wb[name]
            headers = [
                str(candidate.cell(1, c).value or "").strip()
                for c in range(1, candidate.max_column + 1)
            ]
            if "question" in headers and "answerable" in headers:
                ws = candidate
                break
        if ws is None:
            raise ValueError(f"Không tìm thấy sheet câu hỏi trong {wb.sheetnames}")

    headers = [
        str(ws.cell(1, c).value or "").strip()
        for c in range(1, ws.max_column + 1)
    ]
    col_idx = {h: i for i, h in enumerate(headers)}
    chunk_col = "chunk_id" if "chunk_id" in col_idx else "expected_chunk_id"

    required = ["question_id", "question", "answerable", "expected_answer", chunk_col]
    missing = [c for c in required if c not in col_idx]
    if missing:
        raise ValueError(f"Thiếu cột bắt buộc: {missing}")

    rows: List[Dict[str, Any]] = []
    for raw_row in ws.iter_rows(min_row=2, values_only=True):
        q_text = raw_row[col_idx["question"]]
        if q_text is None or not str(q_text).strip():
            continue
        rows.append(
            {
                "question_id": str(raw_row[col_idx["question_id"]] or "").strip(),
                "question": str(q_text).strip(),
                "answerable": str(raw_row[col_idx["answerable"]] or "").strip().lower(),
                "expected_answer": str(raw_row[col_idx["expected_answer"]] or "").strip(),
                "expected_chunks": parse_expected_chunks(raw_row[col_idx[chunk_col]]),
            }
        )
    return rows


def load_chunks_from_jsonl(jsonl_path: Path) -> List[Dict[str, Any]]:
    if not jsonl_path.exists():
        raise FileNotFoundError(f"Không tìm thấy file JSONL: {jsonl_path}")
    return [
        json.loads(line)
        for line in jsonl_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def evaluate_p1_rank(
    retrieved_ids: Sequence[str], expected_ids: Sequence[str]
) -> Tuple[str, Optional[int]]:
    """Chấm Phần 1 (Top-3): Top-1 đúng, Top-3 đúng hoặc Trượt."""
    expected_set = set(expected_ids)
    for idx, cid in enumerate(retrieved_ids[:3], start=1):
        if cid in expected_set:
            return ("Top-1 đúng" if idx == 1 else "Top-3 đúng", idx)
    return ("Trượt", None)


def grade_e2e_response(
    answerable: str,
    expected_chunks: Sequence[str],
    http_code: Optional[int],
    data: Optional[Dict[str, Any]],
    err_msg: str = "",
) -> Dict[str, Any]:
    """Chấm tự động 1 phản hồi POST /ask theo quy ước 2 phần."""
    if http_code != 200 or not isinstance(data, dict):
        return {
            "api_status": "",
            "sources_chunk_ids": "",
            "sources_count": 0,
            "p1_result": "ERROR",
            "actual_answer": "",
            "p2_result": "ERROR",
            "note": err_msg,
        }

    api_status = str(data.get("status", "")).strip()
    answer = str(data.get("answer", "")).strip()
    sources = data.get("sources") or []
    src_ids = [str(s.get("chunk_id", "")).strip() for s in sources if isinstance(s, dict)]
    src_text = ", ".join(
        f"{s.get('chunk_id')} ({s.get('score')})" for s in sources if isinstance(s, dict)
    )

    if answerable == "yes":
        p1_result, _ = evaluate_p1_rank(src_ids, expected_chunks)
        if api_status == "no_information":
            p2_result, note = "SAI", "Từ chối nhầm"
        elif api_status == "answered":
            p2_result, note = "CHỜ_CHẤM_TAY", "Rà tay chọn ĐÚNG / MỘT PHẦN / SAI"
        else:
            p2_result, note = "ERROR", f"status lạ: {api_status}"
    else:
        p1_result = "N/A (no)"
        if api_status == "no_information" and len(sources) == 0:
            p2_result, note = "ĐÚNG", "Từ chối đúng (sources rỗng)"
        elif api_status == "no_information":
            p2_result, note = "SAI", f"Từ chối nhưng còn {len(sources)} nguồn"
        elif api_status == "answered":
            p2_result, note = "SAI", "Bịa/trả lời câu ngoài sổ tay"
        else:
            p2_result, note = "ERROR", f"status lạ: {api_status}"

    return {
        "api_status": api_status,
        "sources_chunk_ids": src_text,
        "sources_count": len(sources),
        "p1_result": p1_result,
        "actual_answer": answer,
        "p2_result": p2_result,
        "note": note,
    }


def pct(num: int, den: int) -> str:
    return "0.0% (0/0)" if den == 0 else f"{num / den * 100:.1f}% ({num}/{den})"


def delta_pct(after_num: int, before_num: int, den: int) -> str:
    if den == 0:
        return "0.0%"
    diff = (after_num - before_num) / den * 100.0
    sign = "+" if diff > 0 else ""
    return f"{sign}{diff:.1f}% ({after_num - before_num:+d})"


def save_results_excel(
    rows: List[Dict[str, Any]],
    columns: List[str],
    out_path: Path,
    add_p2_dropdown: bool = False,
) -> None:
    openpyxl = _import_openpyxl()
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ket_qua_50_cau"

    header_fill = PatternFill("solid", fgColor="2C4A52")
    header_font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Arial", size=10)

    ws.append(columns)
    for c_idx in range(1, len(columns) + 1):
        cell = ws.cell(1, c_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for r_idx, row in enumerate(rows, start=2):
        ws.append([row.get(col, "") for col in columns])
        for c_idx in range(1, len(columns) + 1):
            cell = ws.cell(r_idx, c_idx)
            cell.font = body_font
            cell.alignment = Alignment(vertical="top", wrap_text=True)

    ws.freeze_panes = "A2"
    last_col_letter = openpyxl.utils.get_column_letter(len(columns))
    ws.auto_filter.ref = f"A1:{last_col_letter}{len(rows) + 1}"

    width_hints = {
        "question_id": 12,
        "answerable": 11,
        "question": 42,
        "expected_chunk_id": 18,
        "expected_answer": 46,
        "top3_chunk_ids": 36,
        "top1_score": 12,
        "p1_before": 18,
        "p1_after": 18,
        "changed": 14,
        "http_status": 12,
        "api_status": 16,
        "sources_chunk_ids": 30,
        "sources_count": 13,
        "p1_result": 14,
        "actual_answer": 50,
        "p2_result": 16,
        "note": 32,
        "request_id": 22,
    }
    for c_idx, col_name in enumerate(columns, start=1):
        letter = openpyxl.utils.get_column_letter(c_idx)
        ws.column_dimensions[letter].width = width_hints.get(col_name, 18)

    if add_p2_dropdown and "p2_result" in columns:
        p2_col = openpyxl.utils.get_column_letter(columns.index("p2_result") + 1)
        dv = DataValidation(
            type="list", formula1='"ĐÚNG,MỘT PHẦN,SAI,ERROR"', allow_blank=True
        )
        ws.add_data_validation(dv)
        dv.add(f"{p2_col}2:{p2_col}{len(rows) + 1}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)


def evaluate_threshold_snapshot(
    cached_candidates: List[Tuple[Dict[str, Any], List[Any]]],
    threshold: float,
    filter_fn: Any,
) -> Tuple[Dict[str, int], Dict[str, str]]:
    """Chấm toàn bộ câu hỏi tại 1 mức ngưỡng."""
    stats = {
        "yes_total": 0,
        "yes_top1": 0,
        "yes_top3": 0,
        "yes_miss": 0,
        "yes_false_refusal": 0,
        "no_total": 0,
        "no_blocked_early": 0,
        "no_passed_llm": 0,
    }
    labels: Dict[str, str] = {}

    for item, candidates in cached_candidates:
        qid = item["question_id"]
        kept = filter_fn(candidates, min_score=threshold)
        kept_ids = [c.chunk_id for c in kept]

        if item["answerable"] == "yes":
            stats["yes_total"] += 1
            if not kept:
                stats["yes_false_refusal"] += 1
                stats["yes_miss"] += 1
                labels[qid] = "TỪ_CHỐI_NHẦM"
            else:
                label, _ = evaluate_p1_rank(kept_ids, item["expected_chunks"])
                labels[qid] = label
                if label == "Top-1 đúng":
                    stats["yes_top1"] += 1
                    stats["yes_top3"] += 1
                elif label == "Top-3 đúng":
                    stats["yes_top3"] += 1
                else:
                    stats["yes_miss"] += 1
        else:
            stats["no_total"] += 1
            if not kept:
                stats["no_blocked_early"] += 1
                labels[qid] = "CHẶN_SỚM"
            else:
                stats["no_passed_llm"] += 1
                labels[qid] = "LỌT_LLM"

    return stats, labels


def run_retrieval_mode(args: argparse.Namespace) -> None:
    """Chạy đo TF-IDF và so sánh trước/sau ngưỡng."""
    from app.schemas import RetrievedChunk
    from app.services.retrieval import MIN_SCORE, filter_by_threshold
    from app.services.tfidf_search import TOP_K, TfidfRetriever

    before_t = args.before_threshold
    after_t = MIN_SCORE if args.after_threshold is None else args.after_threshold
    questions = load_questions_from_excel(Path(args.excel), args.sheet)

    if args.jsonl:
        chunks = load_chunks_from_jsonl(Path(args.jsonl))
        source_label = f"JSONL ({args.jsonl})"
    else:
        from app.db.connection import get_connection
        from app.services.tfidf_search import load_chunks_from_postgres

        conn = get_connection()
        try:
            chunks = load_chunks_from_postgres(conn)
        finally:
            conn.close()
        source_label = "PostgreSQL (bảng chunks)"

    if not chunks:
        raise SystemExit("Không có chunk nào để tìm kiếm.")

    retriever = TfidfRetriever(chunks)
    cached_candidates: List[Tuple[Dict[str, Any], List[RetrievedChunk]]] = []
    for item in questions:
        raw_hits = retriever.search(item["question"], top_k=TOP_K)
        candidates = [
            RetrievedChunk(
                chunk_id=h["chunk_id"],
                title=h["title"],
                page=h["page"],
                content=h["content"],
                score=float(h["score"]),
            )
            for h in raw_hits
        ]
        cached_candidates.append((item, candidates))

    before_stats, before_labels = evaluate_threshold_snapshot(
        cached_candidates, before_t, filter_by_threshold
    )
    after_stats, after_labels = evaluate_threshold_snapshot(
        cached_candidates, after_t, filter_by_threshold
    )

    yes_n = after_stats["yes_total"]
    no_n = after_stats["no_total"]

    print("=" * 82)
    print(f"SO SÁNH TỶ LỆ ĐÚNG TRƯỚC VÀ SAU NGƯỠNG ({before_t:.2f} -> {after_t:.2f})")
    print(f"Nguồn: {source_label} ({len(chunks)} chunks) | {len(questions)} câu ({yes_n} yes, {no_n} no)")
    print("=" * 82)
    print(
        f"{'Chỉ số':<32} | {'Trước (' + f'{before_t:.2f}' + ')':<16} | "
        f"{'Sau (' + f'{after_t:.2f}' + ')':<16} | Chênh lệch"
    )
    print("-" * 82)
    summary = [
        ("YES - Top-1 đúng", before_stats["yes_top1"], after_stats["yes_top1"], yes_n),
        ("YES - Top-3 đúng (gồm Top-1)", before_stats["yes_top3"], after_stats["yes_top3"], yes_n),
        ("YES - Trượt", before_stats["yes_miss"], after_stats["yes_miss"], yes_n),
        ("YES - Từ chối nhầm (ngưỡng)", before_stats["yes_false_refusal"], after_stats["yes_false_refusal"], yes_n),
        ("NO  - Chặn sớm tại TF-IDF", before_stats["no_blocked_early"], after_stats["no_blocked_early"], no_n),
        ("NO  - Lọt sang lớp LLM", before_stats["no_passed_llm"], after_stats["no_passed_llm"], no_n),
    ]
    for label, b_val, a_val, den in summary:
        print(f"{label:<32} | {pct(b_val, den):<16} | {pct(a_val, den):<16} | {delta_pct(a_val, b_val, den)}")
    print("=" * 82)

    export_rows: List[Dict[str, Any]] = []
    changed_rows: List[Dict[str, Any]] = []
    after_misses: List[Dict[str, Any]] = []

    for item, candidates in cached_candidates:
        qid = item["question_id"]
        b_lbl = before_labels[qid]
        a_lbl = after_labels[qid]
        top1_score = max((c.score for c in candidates), default=0.0)
        is_changed = b_lbl != a_lbl
        row = {
            "question_id": qid,
            "answerable": item["answerable"],
            "question": item["question"],
            "expected_chunk_id": ";".join(item["expected_chunks"]),
            "top1_score": round(top1_score, 4),
            "top3_chunk_ids": ", ".join(f"{c.chunk_id} ({c.score:.3f})" for c in candidates),
            "p1_before": b_lbl,
            "p1_after": a_lbl,
            "changed": "THAY_ĐỔI" if is_changed else "",
        }
        export_rows.append(row)
        if is_changed:
            changed_rows.append(row)
        if item["answerable"] == "yes" and a_lbl in ("Trượt", "TỪ_CHỐI_NHẦM"):
            after_misses.append(row)

    if changed_rows:
        print(f"\nCác câu đổi trạng thái ({before_t:.2f} -> {after_t:.2f}):")
        for r in changed_rows:
            print(f"  - {r['question_id']} ({r['answerable']}): {r['p1_before']} -> {r['p1_after']} | top1={r['top1_score']}")
    else:
        print(f"\nKhông có câu nào đổi trạng thái giữa {before_t:.2f} và {after_t:.2f}.")

    if after_misses:
        print(f"\nCâu YES bị Trượt / Từ chối nhầm ở ngưỡng {after_t:.2f}:")
        for m in after_misses:
            print(f"  - {m['question_id']} [{m['p1_after']}] expected={m['expected_chunk_id']} | top1={m['top1_score']} | got={m['top3_chunk_ids']}")

    if args.out:
        cols = [
            "question_id",
            "answerable",
            "question",
            "expected_chunk_id",
            "top1_score",
            "top3_chunk_ids",
            "p1_before",
            "p1_after",
            "changed",
        ]
        out_path = Path(args.out)
        save_results_excel(export_rows, cols, out_path)
        print(f"\n[OK] Đã xuất file: {out_path}")


def post_ask(
    api_url: str, question: str, request_id: str, timeout: float
) -> Tuple[Optional[int], Optional[Dict[str, Any]], str]:
    payload = json.dumps({"question": question, "request_id": request_id}).encode("utf-8")
    req = urllib.request.Request(
        api_url,
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.getcode(), json.loads(resp.read().decode("utf-8")), ""
    except urllib.error.HTTPError as err:
        try:
            detail = err.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            detail = str(err)
        return err.code, None, f"HTTP {err.code}: {detail}"
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as err:
        return None, None, f"{type(err).__name__}: {err}"


def run_e2e_mode(args: argparse.Namespace) -> None:
    """Gọi POST /ask lần lượt 50 câu và xuất file Excel chấm Phần 2."""
    questions = load_questions_from_excel(Path(args.excel), args.sheet)
    results: List[Dict[str, Any]] = []

    print(f"Đang gọi {args.api_url} cho {len(questions)} câu (delay={args.delay}s)...")
    for idx, item in enumerate(questions, start=1):
        qid = item["question_id"]
        req_id = f"{args.request_prefix}-{qid}"
        http_code, data, err_msg = post_ask(args.api_url, item["question"], req_id, args.timeout)

        graded = grade_e2e_response(
            item["answerable"], item["expected_chunks"], http_code, data, err_msg
        )
        row: Dict[str, Any] = {
            "question_id": qid,
            "answerable": item["answerable"],
            "request_id": req_id,
            "question": item["question"],
            "expected_chunk_id": ";".join(item["expected_chunks"]),
            "expected_answer": item["expected_answer"],
            "http_status": http_code if http_code is not None else "TIMEOUT/NET",
            **graded,
        }
        print(
            f"[{idx:02d}/{len(questions)}] {qid} ({item['answerable']}) -> "
            f"status={row['api_status'] or 'ERR'} | P1={row['p1_result']} | P2={row['p2_result']}"
        )
        results.append(row)
        if idx < len(questions) and args.delay > 0:
            time.sleep(args.delay)

    out_path = Path(args.out or "ket_qua_eval_50.xlsx")
    cols = [
        "question_id",
        "answerable",
        "request_id",
        "question",
        "expected_chunk_id",
        "sources_chunk_ids",
        "sources_count",
        "p1_result",
        "http_status",
        "api_status",
        "expected_answer",
        "actual_answer",
        "p2_result",
        "note",
    ]
    save_results_excel(results, cols, out_path, add_p2_dropdown=True)
    print(f"\n[OK] Đã lưu kết quả: {out_path}")
    print_e2e_summary(results)


def print_e2e_summary(rows: List[Dict[str, Any]]) -> None:
    total = len(rows)
    errors = [r for r in rows if str(r.get("p2_result", "")).strip().upper() == "ERROR"]
    valid = [r for r in rows if str(r.get("p2_result", "")).strip().upper() != "ERROR"]

    yes_valid = [r for r in valid if r.get("answerable") == "yes"]
    no_valid = [r for r in valid if r.get("answerable") == "no"]

    p1_top1 = sum(1 for r in yes_valid if r.get("p1_result") == "Top-1 đúng")
    p1_top3 = sum(1 for r in yes_valid if r.get("p1_result") in ("Top-1 đúng", "Top-3 đúng"))
    p1_miss = sum(1 for r in yes_valid if r.get("p1_result") == "Trượt")

    yes_dung = sum(1 for r in yes_valid if r.get("p2_result") == "ĐÚNG")
    yes_mp = sum(1 for r in yes_valid if r.get("p2_result") == "MỘT PHẦN")
    yes_sai = sum(1 for r in yes_valid if r.get("p2_result") == "SAI")
    yes_pending = sum(1 for r in yes_valid if r.get("p2_result") not in VALID_P2_LABELS)
    yes_false_refusal = sum(1 for r in yes_valid if r.get("api_status") == "no_information")

    no_dung = sum(1 for r in no_valid if r.get("p2_result") == "ĐÚNG")
    no_sai = sum(1 for r in no_valid if r.get("p2_result") == "SAI")

    print("=" * 68)
    print("TỔNG HỢP END-TO-END (TÁCH RIÊNG ERROR)")
    print("=" * 68)
    print(f"Tổng: {total} | Hợp lệ: {len(valid)} | ERROR: {len(errors)}")
    print(f"\n1. Phần 1 – Tìm kiếm (YES hợp lệ: {len(yes_valid)} câu):")
    print(f"   - Top-1 đúng                 : {pct(p1_top1, len(yes_valid))}")
    print(f"   - Top-3 đúng (gồm Top-1)     : {pct(p1_top3, len(yes_valid))}")
    print(f"   - Trượt                      : {pct(p1_miss, len(yes_valid))}")
    print("\n2. Phần 2 – Trả lời:")
    print(f"   [YES - {len(yes_valid)} câu]:")
    print(f"   - ĐÚNG                       : {pct(yes_dung, len(yes_valid))}")
    print(f"   - MỘT PHẦN                   : {pct(yes_mp, len(yes_valid))}")
    print(f"   - SAI                        : {pct(yes_sai, len(yes_valid))} (từ chối nhầm: {yes_false_refusal})")
    if yes_pending:
        print(f"   - CHỜ CHẤM TAY               : {yes_pending} câu (điền cột p2_result rồi chạy --recalc)")
    print(f"   [NO  - {len(no_valid)} câu]:")
    print(f"   - Từ chối ĐÚNG               : {pct(no_dung, len(no_valid))}")
    print(f"   - Trả lời SAI                : {pct(no_sai, len(no_valid))}")

    if yes_pending == 0:
        print(f"\n   [TỔNG {len(valid)} CÂU HỢP LỆ]:")
        print(f"   - ĐÚNG                       : {pct(yes_dung + no_dung, len(valid))}")
        print(f"   - MỘT PHẦN                   : {pct(yes_mp, len(valid))}")
        print(f"   - SAI                        : {pct(yes_sai + no_sai, len(valid))}")


def run_recalc(file_path: Path) -> None:
    """Tính lại tỷ lệ từ file Excel E2E sau khi đã chấm tay."""
    if not file_path.exists():
        raise FileNotFoundError(f"Không tìm thấy file: {file_path}")
    openpyxl = _import_openpyxl()
    wb = openpyxl.load_workbook(file_path, data_only=True)
    ws = wb.active
    headers = [str(ws.cell(1, c).value or "").strip() for c in range(1, ws.max_column + 1)]
    rows: List[Dict[str, Any]] = []
    for raw in ws.iter_rows(min_row=2, values_only=True):
        if not any(raw):
            continue
        row = {headers[i]: (raw[i] if i < len(raw) else None) for i in range(len(headers))}
        row["answerable"] = str(row.get("answerable") or "").strip().lower()
        row["p1_result"] = str(row.get("p1_result") or "").strip()
        row["p2_result"] = str(row.get("p2_result") or "").strip().upper()
        row["api_status"] = str(row.get("api_status") or "").strip()
        rows.append(row)
    print_e2e_summary(rows)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Đo tỷ lệ đúng trên bộ 50 câu hỏi.")
    parser.add_argument("--mode", choices=["retrieval", "e2e"], help="Chế độ chạy: retrieval hoặc e2e")
    parser.add_argument("--excel", help="File Excel bộ 50 câu (lưu ngoài repo)")
    parser.add_argument("--sheet", default=None, help="Tên sheet câu hỏi")
    parser.add_argument("--jsonl", default=None, help="File JSONL chunks (bỏ trống sẽ đọc PostgreSQL)")
    parser.add_argument("--before-threshold", type=float, default=0.0, help="Ngưỡng trước (mặc định 0.00)")
    parser.add_argument("--after-threshold", type=float, default=None, help="Ngưỡng sau (mặc định MIN_SCORE)")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000/ask", help="URL POST /ask")
    parser.add_argument("--request-prefix", default="eval50", help="Tiền tố request_id")
    parser.add_argument("--delay", type=float, default=1.5, help="Giây nghỉ giữa mỗi request")
    parser.add_argument("--timeout", type=float, default=30.0, help="Timeout mỗi request (giây)")
    parser.add_argument("--out", default=None, help="File Excel xuất kết quả")
    parser.add_argument("--recalc", default=None, help="Tổng hợp lại file Excel đã chấm tay")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.recalc:
        run_recalc(Path(args.recalc))
        return

    if not args.mode or not args.excel:
        parser.error("Cần --mode và --excel, hoặc --recalc FILE.")

    if args.mode == "retrieval":
        run_retrieval_mode(args)
    else:
        run_e2e_mode(args)

if __name__ == "__main__":
    main()