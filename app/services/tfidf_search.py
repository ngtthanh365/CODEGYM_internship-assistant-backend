"""Tìm kiếm đoạn sổ tay bằng TF-IDF."""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

TOP_K = 3
_SOURCE_SUFFIX_RE = re.compile(r"Nguồn:\s*Sổ tay.*$", flags=re.IGNORECASE)
_NON_WORD_RE = re.compile(r"[^\w\s]", flags=re.UNICODE)
_MULTI_SPACE_RE = re.compile(r"\s+")
_SQL_ROW_RE = re.compile(
    r"\('(handbook-\d+)',\s*'((?:[^']|'')*)',\s*(\d+),\s*'((?:[^']|'')*)'\)"
)

def normalize_text(text: str) -> str:
    """Chuẩn hóa chữ thường, bỏ dấu câu và phần ghi nguồn lặp."""
    if not text:
        return ""
    cleaned = _SOURCE_SUFFIX_RE.sub("", text).lower()
    cleaned = _NON_WORD_RE.sub(" ", cleaned)
    return _MULTI_SPACE_RE.sub(" ", cleaned).strip()

class TfidfRetriever:
    """Bộ tìm kiếm TF-IDF trên danh sách chunks."""

    def __init__(self, chunks: list[dict[str, Any]]) -> None:
        if not chunks:
            raise ValueError("Danh sách chunks không được rỗng.")

        self.chunks = list(chunks)
        # Lặp title 2 lần để ưu tiên từ khóa ở tiêu đề
        corpus = [
            normalize_text(f"{c['title']} {c['title']} {c['content']}")
            for c in self.chunks
        ]
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True,
        )
        self.tfidf_matrix = self.vectorizer.fit_transform(corpus)

    def search(
        self,
        question: str,
        top_k: int = TOP_K,
    ) -> list[dict[str, Any]]:
        """Tìm tối đa top_k đoạn liên quan nhất kèm điểm score."""
        if top_k <= 0:
            return []

        q_norm = normalize_text(question)
        if not q_norm:
            return []

        q_vec = self.vectorizer.transform([q_norm])
        scores = cosine_similarity(q_vec, self.tfidf_matrix).flatten()

        limit = min(top_k, len(self.chunks))
        top_indices = scores.argsort()[::-1][:limit]

        results: list[dict[str, Any]] = []
        for idx in top_indices:
            chunk = self.chunks[idx]
            results.append(
                {
                    "chunk_id": str(chunk["chunk_id"]),
                    "title": str(chunk["title"]),
                    "page": int(chunk["page"]),
                    "content": str(chunk["content"]),
                    "score": round(float(scores[idx]), 4),
                }
            )
        return results

def find_top_chunks(
    question: str,
    chunks: list[dict[str, Any]],
    top_k: int = TOP_K,
) -> list[dict[str, Any]]:
    """Hàm gọi nhanh trả về top_k đoạn phù hợp nhất kèm metadata."""
    if not chunks or not question or not question.strip():
        return []
    retriever = TfidfRetriever(chunks)
    return retriever.search(question=question, top_k=top_k)

def load_chunks_from_postgres(conn: Any) -> list[dict[str, Any]]:
    """Đọc danh sách chunks từ bảng PostgreSQL."""
    query = (
        "SELECT chunk_id, title, page, content "
        "FROM chunks ORDER BY chunk_id;"
    )
    with conn.cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()
    return [
        {
            "chunk_id": str(row[0]),
            "title": str(row[1]),
            "page": int(row[2]),
            "content": str(row[3]),
        }
        for row in rows
    ]

def load_chunks_from_csv(csv_path: str | Path) -> list[dict[str, Any]]:
    """Đọc chunks từ file CSV (test local)."""
    loaded: list[dict[str, Any]] = []
    with Path(csv_path).open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            loaded.append(
                {
                    "chunk_id": str(row["chunk_id"]).strip(),
                    "title": str(row["title"]).strip(),
                    "page": int(row["page"]),
                    "content": str(row["content"]).strip(),
                }
            )
    return loaded

def load_chunks_from_sql(sql_path: str | Path) -> list[dict[str, Any]]:
    """Đọc chunks từ file seed SQL (test local)."""
    sql_text = Path(sql_path).read_text(encoding="utf-8")
    loaded: list[dict[str, Any]] = []
    for match in _SQL_ROW_RE.finditer(sql_text):
        chunk_id, title, page, content = match.groups()
        loaded.append(
            {
                "chunk_id": chunk_id,
                "title": title.replace("''", "'"),
                "page": int(page),
                "content": content.replace("''", "'"),
            }
        )
    return loaded