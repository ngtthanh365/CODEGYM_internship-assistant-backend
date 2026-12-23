"""Unit test cho module tfidf_search (dữ liệu giả lập)."""

import unittest

from app.services.tfidf_search import TOP_K, TfidfRetriever, find_top_chunks

HANDBOOK_CHUNKS = [
    {
        "chunk_id": "handbook-0001",
        "title": "Quy định xin nghỉ phép",
        "page": 1,
        "content": (
            "Nhân viên cần báo quản lý trước ít nhất một ngày khi xin nghỉ."
        ),
    },
    {
        "chunk_id": "handbook-0002",
        "title": "Hướng dẫn bảng công việc",
        "page": 2,
        "content": (
            "Bảng gồm năm cột, mỗi người làm tối đa hai việc cùng lúc."
        ),
    },
    {
        "chunk_id": "handbook-0003",
        "title": "Lịch họp buổi sáng",
        "page": 3,
        "content": (
            "Cả nhóm họp đứng lúc 8h30 để báo việc đã làm và vướng mắc."
        ),
    },
    {
        "chunk_id": "handbook-0004",
        "title": "Quy định bảo mật tài khoản",
        "page": 4,
        "content": (
            "Không chia sẻ mật khẩu, khóa API hoặc dữ liệu lên repo công khai."
        ),
    },
]


class TestTfidfSearch(unittest.TestCase):
    """Kiểm thử chức năng tìm kiếm TF-IDF trên dữ liệu mẫu."""

    def test_search_returns_top_k_with_expected_fields(self) -> None:
        retriever = TfidfRetriever(HANDBOOK_CHUNKS)
        results = retriever.search("Xin nghỉ phép báo trước bao lâu?")

        self.assertEqual(len(results), TOP_K)
        self.assertEqual(results[0]["chunk_id"], "handbook-0001")
        self.assertGreaterEqual(results[0]["score"], results[1]["score"])
        self.assertGreaterEqual(results[1]["score"], results[2]["score"])
        expected_keys = {"chunk_id", "title", "page", "content", "score"}
        self.assertEqual(set(results[0].keys()), expected_keys)
        self.assertIsInstance(results[0]["page"], int)
        self.assertIsInstance(results[0]["score"], float)

    def test_search_empty_question_returns_empty_list(self) -> None:
        retriever = TfidfRetriever(HANDBOOK_CHUNKS)
        self.assertEqual(retriever.search("   "), [])

    def test_find_top_chunks_helper(self) -> None:
        results = find_top_chunks(
            "Không chia sẻ khóa API",
            HANDBOOK_CHUNKS,
            top_k=2,
        )
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["chunk_id"], "handbook-0004")

    def test_empty_chunks_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            TfidfRetriever([])


if __name__ == "__main__":
    unittest.main()