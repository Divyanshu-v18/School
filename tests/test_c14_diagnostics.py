"""Focused, database-free checks for C14 error handling."""

from contextlib import contextmanager
from pathlib import Path
import logging
import sys

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "admin/backend"))
import main
from routers import non_teaching_staff as staff


class StaffCursor:
    def __init__(self, fail_drivers=False):
        self.fail_drivers = fail_drivers
        self.sql = ""

    def execute(self, sql, params=()):
        self.sql = sql
        if self.fail_drivers and "FROM transport_drivers" in sql:
            raise RuntimeError("synthetic driver query failure")

    def fetchone(self):
        return None

    def fetchall(self):
        if "FROM transport_drivers" in self.sql:
            return [{"staff_id": 2, "driver_id": 3, "full_name": "Fixture Driver"}]
        return []


def staff_db(cursor):
    @contextmanager
    def db_cursor(**kwargs):
        yield cursor, object()
    return db_cursor


def test_invalid_setting_logs_key_without_value(caplog):
    class Cursor:
        def execute(self, sql, params):
            pass
        def fetchone(self):
            return {"setting_value": "private-value-not-valid-json"}

    with caplog.at_level(logging.WARNING):
        assert staff._get_setting(Cursor(), "fixture_setting", default={}) == {}
    assert "fixture_setting" in caplog.text
    assert "JSONDecodeError" in caplog.text
    assert "private-value" not in caplog.text


def test_valid_setting_and_unexpected_parser_errors(monkeypatch):
    class Cursor:
        def execute(self, sql, params):
            pass
        def fetchone(self):
            return {"setting_value": '{"enabled": true}'}

    assert staff._get_setting(Cursor(), "fixture_setting") == {"enabled": True}
    def broken_parser(value):
        raise RuntimeError("unexpected failure")
    monkeypatch.setattr(staff.json, "loads", broken_parser)
    with pytest.raises(RuntimeError, match="unexpected failure"):
        staff._get_setting(Cursor(), "fixture_setting")


def test_staff_listing_returns_complete_response(monkeypatch):
    monkeypatch.setattr(staff, "db_cursor", staff_db(StaffCursor()))
    assert staff.list_non_teaching_staff()[0]["staff_key"] == "driver_3"


def test_staff_listing_driver_error_returns_500_with_traceback(monkeypatch, caplog):
    monkeypatch.setattr(staff, "db_cursor", staff_db(StaffCursor(fail_drivers=True)))
    with caplog.at_level(logging.ERROR), pytest.raises(HTTPException) as caught:
        staff.list_non_teaching_staff()
    assert caught.value.status_code == 500
    assert "synthetic driver query failure" in caplog.text
    assert "Traceback" in caplog.text


class Connection:
    def __init__(self, connected=True, close_error=False):
        self.connected = connected
        self.close_error = close_error
        self.closed = False

    def is_connected(self):
        return self.connected

    def close(self):
        self.closed = True
        if self.close_error:
            raise RuntimeError("synthetic close failure")


def test_database_diagnostic_success(monkeypatch):
    conn = Connection()
    monkeypatch.setattr(main, "get_db_connection", lambda: conn)
    assert main.test_database() == {"message": "MySQL connection successful"}
    assert conn.closed


def test_database_diagnostic_disconnected_and_cleanup(monkeypatch, caplog):
    conn = Connection(connected=False, close_error=True)
    monkeypatch.setattr(main, "get_db_connection", lambda: conn)
    with caplog.at_level(logging.ERROR), pytest.raises(HTTPException) as caught:
        main.test_database()
    assert caught.value.status_code == 503
    assert caught.value.detail == "MySQL connection failed"
    assert conn.closed
    assert "Database connectivity test cleanup failed" in caplog.text
    assert "Traceback" in caplog.text


def test_database_diagnostic_connection_error_has_safe_response(monkeypatch, caplog):
    def unavailable():
        raise RuntimeError("synthetic private connection detail")
    monkeypatch.setattr(main, "get_db_connection", unavailable)
    with caplog.at_level(logging.ERROR), pytest.raises(HTTPException) as caught:
        main.test_database()
    assert caught.value.status_code == 503
    assert "private" not in caught.value.detail
    assert "Traceback" in caplog.text


def test_http_failure_statuses(monkeypatch):
    monkeypatch.setattr(main, "get_authenticated_user", lambda *args: {"id": 1, "role": "admin"})
    main.app.dependency_overrides[main.require_admin_session] = lambda: {"id": 1, "role": "admin"}
    monkeypatch.setattr(staff, "db_cursor", staff_db(StaffCursor(fail_drivers=True)))
    monkeypatch.setattr(main, "get_db_connection", lambda: Connection(connected=False))
    try:
        client = TestClient(main.app)
        staff_response = client.get("/non-teaching-staff")
        db_response = client.get("/test-db")
        assert staff_response.status_code == 500
        assert staff_response.json() == {"detail": "Could not retrieve non-teaching staff."}
        assert db_response.status_code == 503
        assert db_response.json() == {"detail": "MySQL connection failed"}
    finally:
        main.app.dependency_overrides.pop(main.require_admin_session, None)
