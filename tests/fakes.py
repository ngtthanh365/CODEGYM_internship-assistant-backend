"""Đối tượng giả dùng chung cho các bài test (dữ liệu giả, KHÔNG phải sổ tay thật)."""

from app.schemas import RetrievedChunk

FAKE_ROWS = [
    (
        "fake-0001",
        "Quy định nghỉ phép",
        3,
        "Thực tập sinh gửi đơn xin nghỉ phép cho mentor trước hai ngày làm việc.",
    ),
    (
        "fake-0002",
        "Giờ làm việc",
        5,
        "Giờ làm việc từ tám giờ đến mười bảy giờ các ngày trong tuần.",
    ),
    (
        "fake-0003",
        "Trang phục",
        7,
        "Thực tập sinh mặc trang phục lịch sự khi đến công ty.",
    ),
]

FAKE_CHUNK = RetrievedChunk(
    chunk_id="fake-0001",
    title="Quy định nghỉ phép",
    page=3,
    content="Thực tập sinh gửi đơn xin nghỉ phép cho mentor trước hai ngày làm việc.",
    score=0.63,
)


class FakeCursor:
    """Con trỏ giả: ghi lại câu SQL và trả các dòng đã định sẵn."""

    def __init__(self, rows, error=None):
        self._rows = rows
        self._error = error
        self.executed = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query):
        if self._error is not None:
            raise self._error
        self.executed.append(query)

    def fetchall(self):
        return self._rows


class FakeConnection:
    """Kết nối PostgreSQL giả, theo dõi việc đóng kết nối."""

    def __init__(self, rows=None, error=None):
        self.cursor_obj = FakeCursor(FAKE_ROWS if rows is None else rows, error)
        self.closed = False

    def cursor(self):
        return self.cursor_obj

    def close(self):
        self.closed = True


class FakeLLM:
    """LLM giả: trả câu cố định và ghi lại prompt đã nhận."""

    def __init__(self, answer="Theo sổ tay thực tập, câu trả lời giả."):
        self.answer = answer
        self.calls = []

    def generate(self, system_prompt, user_prompt):
        self.calls.append((system_prompt, user_prompt))
        return self.answer