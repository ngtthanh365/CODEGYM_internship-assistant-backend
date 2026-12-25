"""Kiểm thử kết nối PostgreSQL (không kết nối DB thật)."""

import logging

import psycopg2
import pytest

from app.db.connection import CONNECT_TIMEOUT_SECONDS, get_connection
from app.errors import UpstreamUnavailableError

FAKE_URL = "postgresql://fake_user:fake-pass-123@db.example.invalid:5432/fake_db"


def test_get_connection_uses_database_url_and_timeout(monkeypatch):
    captured = {}

    def fake_connect(dsn, **kwargs):
        captured["dsn"] = dsn
        captured["kwargs"] = kwargs
        return "ket-noi-gia"

    monkeypatch.setenv("DATABASE_URL", FAKE_URL)
    monkeypatch.setattr("app.db.connection.psycopg2.connect", fake_connect)

    assert get_connection() == "ket-noi-gia"
    assert captured["dsn"] == FAKE_URL
    assert captured["kwargs"] == {"connect_timeout": CONNECT_TIMEOUT_SECONDS}


@pytest.mark.parametrize(
    "value", ["", "postgresql://USER:PASSWORD@HOST:PORT/DB_NAME"]
)
def test_missing_or_placeholder_url_raises_without_connecting(monkeypatch, value):
    def fail_connect(*args, **kwargs):
        raise AssertionError("Không được kết nối khi thiếu cấu hình")

    monkeypatch.setenv("DATABASE_URL", value)
    monkeypatch.setattr("app.db.connection.psycopg2.connect", fail_connect)

    with pytest.raises(UpstreamUnavailableError):
        get_connection()


def test_connection_failure_hides_credentials(monkeypatch, caplog):
    def fake_connect(dsn, **kwargs):
        raise psycopg2.OperationalError(f"khong ket noi duoc {dsn}")

    monkeypatch.setenv("DATABASE_URL", FAKE_URL)
    monkeypatch.setattr("app.db.connection.psycopg2.connect", fake_connect)

    with caplog.at_level(logging.DEBUG):
        with pytest.raises(UpstreamUnavailableError) as error_info:
            get_connection()

    assert "fake-pass-123" not in str(error_info.value)
    assert "fake-pass-123" not in caplog.text