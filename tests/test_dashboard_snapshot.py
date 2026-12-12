"""Transaction wiring checks; these do not prove database isolation."""
from contextlib import contextmanager
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "admin/backend"))
from routers import dashboard, fees
import database


def test_dashboard_shares_cursor_with_fee_overview(monkeypatch):
    statements = []
    scopes = []

    class Cursor:
        def execute(self, sql, params=()):
            statements.append(sql)

        def fetchone(self):
            return dict(total_students=5, total_classes=2, total_teachers=3,
                        active_notices=0, upcoming_exams=0, total_fees_collected=100)

        def fetchall(self):
            return [{"setting_key":"academic_year","setting_value":"2026-2027"}] if "school_settings" in statements[-1] else []

    cursor = Cursor()
    connection = Mock()

    @contextmanager
    def context(**kwargs):
        scopes.append(kwargs)
        yield cursor, connection

    def overview(cur, year):
        assert cur is cursor
        return {"summary": {"collected": 100}}

    monkeypatch.setattr(dashboard, "db_cursor", context)
    monkeypatch.setattr(fees, "fee_overview_from_cursor", overview)
    result = dashboard.get_dashboard_stats()
    assert scopes == [{"dictionary": True, "autocommit": False}]
    connection.rollback.assert_called_once_with()
    connection.commit.assert_not_called()
    assert statements[:2] == [
        "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ",
        "START TRANSACTION WITH CONSISTENT SNAPSHOT",
    ]
    assert all(sql.lstrip().startswith("SELECT") for sql in statements[2:])
    assert not any("FOR UPDATE" in sql or "FOR SHARE" in sql for sql in statements)
    assert result["total_students"] == 5
    assert result["total_teachers"] == 3
    assert result["total_fees_collected"] == 100
    assert result["fee_summary"] == {"collected": 100}
    assert set(result) == {"academic_year", "session_revision", "fee_academic_year", "fee_summary", "total_students",
        "total_teachers", "total_classes", "attendance_today", "active_notices",
        "upcoming_exams", "total_fees_collected", "recent_notices", "upcoming_events"}


class SnapshotConnection:
    """In-memory transaction double; never connects to a database."""

    def __init__(self, fail=False):
        self.events = []
        self.statements = []
        self.pending = []
        self.records = []
        self.fail = fail
        self.in_transaction = False

    def cursor(self, **kwargs):
        owner = self

        class Cursor:
            def execute(self, sql, params=()):
                owner.statements.append(sql)
                if sql.startswith("START TRANSACTION"):
                    assert not owner.in_transaction
                    owner.in_transaction = True
                if owner.fail and sql.startswith("SELECT"):
                    raise RuntimeError("simulated query failure")

            def fetchone(self):
                return dict(total_students=0, total_classes=0, total_teachers=0,
                            active_notices=0, upcoming_exams=0, total_fees_collected=0)

            def fetchall(self):
                return [{"setting_key":"academic_year","setting_value":"2026-2027"}] if "school_settings" in owner.statements[-1] else []

            def close(self):
                owner.events.append("cursor.close")

        return Cursor()

    def rollback(self):
        self.events.append("rollback")
        self.pending.clear()
        self.in_transaction = False

    def commit(self):
        self.events.append("commit")
        self.records.extend(self.pending)
        self.pending.clear()
        self.in_transaction = False

    def close(self):
        self.events.append("connection.close")
        assert not self.in_transaction


@pytest.fixture
def snapshot_connection(monkeypatch):
    connection = SnapshotConnection()
    monkeypatch.setattr(database, "get_connection_by_name", lambda name: connection)
    return connection


def test_empty_dashboard_uses_real_fee_summary_and_releases_snapshot(snapshot_connection):
    connection = snapshot_connection
    for _ in range(2):  # Reacquiring the same connection must start a fresh transaction.
        result = dashboard.get_dashboard_stats()
        for key in ("total_students", "total_classes", "total_teachers",
                    "active_notices", "upcoming_exams", "total_fees_collected"):
            assert result[key] == 0
        assert all(value == 0 for value in result["fee_summary"].values())
        assert result["attendance_today"] == {"Present": 0, "Absent": 0, "Late": 0}
        assert result["recent_notices"] == result["upcoming_events"] == []
    assert connection.events == ["rollback", "cursor.close", "connection.close"] * 2
    assert connection.records == connection.pending == []
    assert all(sql.lstrip().startswith(("SELECT", "SET TRANSACTION ISOLATION LEVEL",
                                       "START TRANSACTION WITH CONSISTENT SNAPSHOT"))
               for sql in connection.statements)
    assert not any("READ ONLY" in sql for sql in connection.statements)


def test_unintended_pending_write_is_discarded(snapshot_connection, monkeypatch):
    def overview(cursor, year):
        snapshot_connection.pending.append("accidental write")
        return {"summary": {"collected": 0}}

    monkeypatch.setattr(fees, "fee_overview_from_cursor", overview)
    dashboard.get_dashboard_stats()
    assert snapshot_connection.pending == snapshot_connection.records == []
    assert snapshot_connection.events == ["rollback", "cursor.close", "connection.close"]


def test_dashboard_exception_rolls_back_and_releases_connection(snapshot_connection):
    snapshot_connection.fail = True
    with pytest.raises(HTTPException) as error:
        dashboard.get_dashboard_stats()
    assert error.value.status_code == 500
    assert snapshot_connection.events == ["rollback", "cursor.close", "connection.close"]
    snapshot_connection.fail = False
    assert dashboard.get_dashboard_stats()["total_students"] == 0


@pytest.mark.parametrize("fail", [False, True])
def test_shared_write_transaction_behavior_is_unchanged(snapshot_connection, fail):
    def write():
        with database.db_cursor() as (cursor, connection):
            connection.in_transaction = True
            connection.pending.append("intended write")
            if fail:
                raise ValueError("simulated failure")

    if fail:
        with pytest.raises(ValueError):
            write()
    else:
        write()
    assert snapshot_connection.records == ([] if fail else ["intended write"])
    assert snapshot_connection.events == ["rollback" if fail else "commit",
                                          "cursor.close", "connection.close"]
