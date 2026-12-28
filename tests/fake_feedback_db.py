"""DB giả cho bảng feedback: trả kết quả theo kịch bản và ghi lại các câu SQL."""

import psycopg2


class ScriptedCursor:
    """Con trỏ giả: mỗi lần execute lấy một kết quả đã định sẵn theo thứ tự."""

    def __init__(self, script, error=None):
        self._script = list(script)
        self._error = error
        self._current = {"rowcount": 0, "rows": []}
        self.executed = []  # danh sách (câu SQL, tham số)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params=None):
        if self._error is not None:
            raise self._error
        self.executed.append((query, params))
        self._current = self._script.pop(0) if self._script else {}
        self._current.setdefault("rowcount", 0)
        self._current.setdefault("rows", [])

    @property
    def rowcount(self):
        return self._current["rowcount"]

    def fetchone(self):
        rows = self._current["rows"]
        return rows[0] if rows else None

    def fetchall(self):
        return self._current["rows"]


class ScriptedConnection:
    """Kết nối giả: theo dõi commit, rollback và close."""

    def __init__(self, script=(), error=None):
        self.cursor_obj = ScriptedCursor(script, error)
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return self.cursor_obj

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def db_error(message="loi gia lap"):
    """Tạo một lỗi PostgreSQL giả (không có pgcode)."""
    return psycopg2.OperationalError(message)