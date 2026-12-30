"""Kiểm thử logic chấm tự động của scripts/eval_50.py (dùng dữ liệu giả)."""

from app.schemas import RetrievedChunk
from app.services.retrieval import filter_by_threshold
from scripts.eval_50 import (
    evaluate_p1_rank,
    evaluate_threshold_snapshot,
    grade_e2e_response,
    parse_expected_chunks,
)


def _chunk(cid: str, score: float) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=cid,
        title="Tiêu đề giả",
        page=1,
        content="Nội dung giả",
        score=score,
    )


def test_parse_expected_chunks():
    assert parse_expected_chunks("handbook-0001; handbook-0002") == [
        "handbook-0001",
        "handbook-0002",
    ]
    assert parse_expected_chunks(None) == []
    assert parse_expected_chunks("nan") == []


def test_evaluate_p1_rank():
    assert evaluate_p1_rank(["c1", "c2", "c3"], ["c1"]) == ("Top-1 đúng", 1)
    assert evaluate_p1_rank(["c1", "c2", "c3"], ["c3"]) == ("Top-3 đúng", 3)
    assert evaluate_p1_rank(["c1", "c2", "c3"], ["c9"]) == ("Trượt", None)


def test_threshold_snapshot_before_and_after():
    cached = [
        (
            {"question_id": "Q1", "answerable": "yes", "expected_chunks": ["c1"]},
            [_chunk("c1", 0.25)],
        ),
        (
            {"question_id": "Q2", "answerable": "yes", "expected_chunks": ["c2"]},
            [_chunk("c2", 0.12)],
        ),
        (
            {"question_id": "Q3", "answerable": "no", "expected_chunks": []},
            [_chunk("c3", 0.08)],
        ),
    ]

    before, _ = evaluate_threshold_snapshot(cached, 0.00, filter_by_threshold)
    after, labels = evaluate_threshold_snapshot(cached, 0.10, filter_by_threshold)

    assert before["no_blocked_early"] == 0
    assert after["no_blocked_early"] == 1
    assert after["yes_top1"] == 2
    assert after["yes_false_refusal"] == 0
    assert labels["Q3"] == "CHẶN_SỚM"

    strict, strict_labels = evaluate_threshold_snapshot(cached, 0.20, filter_by_threshold)
    assert strict["yes_false_refusal"] == 1
    assert strict_labels["Q2"] == "TỪ_CHỐI_NHẦM"


def test_grade_e2e_refusal_rules():
    # Câu ngoài sổ tay: từ chối đúng và sources rỗng
    ok = grade_e2e_response(
        "no", [], 200, {"status": "no_information", "answer": "Hỏi mentor", "sources": []}
    )
    assert ok["p2_result"] == "ĐÚNG"

    # Câu ngoài sổ tay: từ chối nhưng vẫn trả sources -> SAI
    bad_src = grade_e2e_response(
        "no",
        [],
        200,
        {
            "status": "no_information",
            "answer": "Hỏi mentor",
            "sources": [{"chunk_id": "c1", "score": 0.2}],
        },
    )
    assert bad_src["p2_result"] == "SAI"

    # Câu ngoài sổ tay: bịa câu trả lời -> SAI
    hallucinated = grade_e2e_response(
        "no", [], 200, {"status": "answered", "answer": "Bịa", "sources": []}
    )
    assert hallucinated["p2_result"] == "SAI"

    # Câu trong sổ tay: bị từ chối nhầm -> SAI
    false_refusal = grade_e2e_response(
        "yes", ["c1"], 200, {"status": "no_information", "answer": "Hỏi mentor", "sources": []}
    )
    assert false_refusal["p2_result"] == "SAI"

    # Lỗi HTTP -> ERROR (tách riêng khỏi tỷ lệ đúng/sai)
    err = grade_e2e_response("yes", ["c1"], 503, None, "HTTP 503")
    assert err["p1_result"] == "ERROR"
    assert err["p2_result"] == "ERROR"