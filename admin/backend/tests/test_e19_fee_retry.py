"""Focused isolated tests for E19-02 — Fee Payment Transaction Conflict Retry."""

import json
import os
import re
import sqlite3
import sys
from contextlib import contextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path

import mysql.connector
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_NAME", "test_db")
os.environ.setdefault("ADMIN_USERNAME", "admin@test.local")
os.environ.setdefault("ADMIN_PASSWORD", "TestAdminPass123!")

import database  # noqa: E02
import main  # noqa: E402
import routers.fees as fees_router  # noqa: E402


def _normalize_param(v):
    if isinstance(v, Decimal):
        return str(v)
    if hasattr(v, "isoformat"):
        return v.isoformat()
    return v


def _parse_row(row):
    for k in ("amount_paid", "amount", "principal", "late_fee", "before_credit", "before_due"):
        if k in row and row[k] is not None and not isinstance(row[k], Decimal):
            row[k] = Decimal(str(row[k]))
    for k in ("payment_date", "effective_date", "deadline"):
        if k in row and isinstance(row[k], str):
            row[k] = date.fromisoformat(row[k])
    return row


class _FakeMySQLError(mysql.connector.errors.DatabaseError):
    def __init__(self, errno, msg="simulated error"):
        super().__init__(msg=msg, errno=errno)


class _RetryCursor:
    def __init__(self, cur, dictionary=False):
        self._cur = cur
        self._dictionary = dictionary
        self.lastrowid = None
        self.rowcount = 0

    def execute(self, query, params=()):
        q = query.replace("%s", "?").replace("UTC_TIMESTAMP(6)", "CURRENT_TIMESTAMP")
        q = re.sub(r"\s+FOR\s+(UPDATE|SHARE)\b", "", q, flags=re.IGNORECASE)
        clean = tuple(_normalize_param(p) for p in params)
        try:
            self._cur.execute(q, clean)
        except sqlite3.IntegrityError as exc:
            raise mysql.connector.IntegrityError(msg=str(exc), errno=1062) from exc
        self.lastrowid = self._cur.lastrowid
        self.rowcount = self._cur.rowcount

    def fetchone(self):
        row = self._cur.fetchone()
        if row is None:
            return None
        return _parse_row(dict(row)) if self._dictionary else tuple(row)

    def fetchall(self):
        rows = self._cur.fetchall()
        return [_parse_row(dict(r)) if self._dictionary else tuple(r) for r in rows]

    def close(self):
        self._cur.close()


class _FakeConn:
    def __init__(self, sqlite_conn, *, fail_on_insert_errno=None, fail_on_commit_errno=None, fail_rollback=False, stats=None):
        self._conn = sqlite_conn
        self._fail_on_insert_errno = fail_on_insert_errno
        self._fail_on_commit_errno = fail_on_commit_errno
        self._fail_rollback = fail_rollback
        self._stats = stats
        self._conn.execute("BEGIN")

    def cursor(self, dictionary=False):
        raw = self._conn.cursor()
        wrapper = _RetryCursor(raw, dictionary=dictionary)
        orig_exec = wrapper.execute

        def guarded_exec(query, params=()):
            if self._fail_on_insert_errno is not None and "INSERT INTO fee_payments" in query:
                err = self._fail_on_insert_errno
                self._fail_on_insert_errno = None
                raise _FakeMySQLError(err)
            return orig_exec(query, params)

        wrapper.execute = guarded_exec
        return wrapper

    def commit(self):
        if self._fail_on_commit_errno is not None:
            raise _FakeMySQLError(self._fail_on_commit_errno)
        self._conn.commit()
        self._stats["commits"] += 1

    def rollback(self):
        self._stats["rollbacks"] += 1
        self._conn.rollback()
        if self._fail_rollback:
            raise RuntimeError("Rollback connection failure")

    def close(self):
        self._stats["closes"] += 1
        if self._conn.in_transaction:
            self._conn.rollback()


@pytest.fixture
def fee_retry_env(monkeypatch, tmp_path):
    db_file = tmp_path / "e19_fee.sqlite"
    conn = sqlite3.connect(str(db_file), check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row

    conn.executescript(
        """
        CREATE TABLE school_settings (
            setting_id INTEGER PRIMARY KEY AUTOINCREMENT,
            setting_key TEXT UNIQUE NOT NULL,
            setting_value TEXT NOT NULL
        );
        CREATE TABLE student_details (
            student_id INTEGER PRIMARY KEY,
            full_name TEXT NOT NULL
        );
        CREATE TABLE student_personal_details (
            student_id INTEGER PRIMARY KEY,
            admission_no TEXT,
            class TEXT,
            section TEXT
        );
        CREATE TABLE fee_structure (
            fee_id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_name TEXT NOT NULL,
            fee_type TEXT NOT NULL,
            amount TEXT NOT NULL,
            academic_year TEXT NOT NULL
        );
        CREATE TABLE fee_payments (
            payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            student_name TEXT NOT NULL,
            class_name TEXT NOT NULL,
            fee_type TEXT NOT NULL,
            fee_period TEXT,
            amount_paid TEXT NOT NULL,
            payment_date TEXT NOT NULL,
            payment_mode TEXT NOT NULL,
            status TEXT NOT NULL,
            remarks TEXT
        );
        CREATE TABLE fee_receipt_sources (
            payment_id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL,
            academic_year TEXT NOT NULL,
            head_id INTEGER NOT NULL,
            request_key TEXT UNIQUE,
            request_fingerprint TEXT
        );
        CREATE TABLE fee_obligations (
            obligation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            academic_year TEXT NOT NULL,
            head_id INTEGER NOT NULL,
            period_key TEXT NOT NULL,
            class_key TEXT NOT NULL,
            effective_date TEXT NOT NULL,
            deadline TEXT,
            principal TEXT NOT NULL,
            late_fee TEXT NOT NULL
        );
        CREATE TABLE fee_allocations (
            allocation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            payment_id INTEGER NOT NULL,
            obligation_id INTEGER NOT NULL,
            amount TEXT NOT NULL,
            kind TEXT NOT NULL,
            effective_date TEXT NOT NULL,
            processed_at TEXT DEFAULT CURRENT_TIMESTAMP,
            actor TEXT DEFAULT 'admin',
            reason TEXT,
            request_key TEXT,
            before_credit TEXT NOT NULL,
            before_due TEXT NOT NULL
        );
        CREATE TABLE fee_fine_waivers (
            waiver_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            academic_year TEXT NOT NULL,
            fee_type TEXT NOT NULL,
            fee_period TEXT NOT NULL,
            reason TEXT,
            UNIQUE (student_id, academic_year, fee_type, fee_period)
        );
        CREATE TABLE fee_audit_logs (
            audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_utc TEXT,
            action TEXT NOT NULL,
            entity_id INTEGER,
            actor_id INTEGER,
            actor_name TEXT,
            actor_role TEXT,
            student_id INTEGER,
            payment_id INTEGER,
            academic_year TEXT,
            previous_values TEXT,
            updated_values TEXT,
            reason TEXT
        );
        """
    )

    heads = [
        {"head_id": 1, "name": "Monthly Fee", "system_code": "MONTHLY_FEE", "frequency": "monthly", "is_active": True, "due_day": 5, "late_fee": 0},
        {"head_id": 2, "name": "Advance Payment", "system_code": "ADVANCE_PAYMENT", "frequency": "one_time", "is_active": True, "due_day": None, "late_fee": None},
    ]
    conn.execute("INSERT INTO school_settings (setting_key, setting_value) VALUES (?, ?)", ("fee_heads:2026-2027", json.dumps(heads)))
    conn.execute("INSERT INTO fee_structure (class_name, fee_type, amount, academic_year) VALUES ('1', 'Monthly Fee', '1000.00', '2026-2027')")
    conn.execute("INSERT INTO student_details (student_id, full_name) VALUES (1, 'Aarav')")
    conn.execute("INSERT INTO student_personal_details (student_id, admission_no, class, section) VALUES (1, 'ADM1', '1', 'A')")

    monkeypatch.setattr(fees_router, "_today", lambda: date(2026, 4, 3))
    monkeypatch.setattr(fees_router, "_WAIVER_TABLE_READY", True)
    monkeypatch.setattr(database.time, "sleep", lambda *_: None)

    active_user = {"id": 1, "username": "admin@test.local", "role": "admin", "name": "Admin", "avatar": "AD"}
    monkeypatch.setattr(main, "get_authenticated_user", lambda auth=None, cookie=None: active_user)

    @contextmanager
    def _noop_lifespan(app):
        yield

    monkeypatch.setattr(main.app.router, "lifespan_context", lambda app: _noop_lifespan(app))
    conn.execute("CREATE TABLE IF NOT EXISTS school_settings(setting_key TEXT PRIMARY KEY,setting_value TEXT)")
    conn.execute("INSERT INTO school_settings(setting_key,setting_value) VALUES ('academic_year','2026-2027');")
    conn.commit()
    yield TestClient(main.app, headers={"X-Academic-Session-Revision":"0"}), conn, monkeypatch
    conn.close()


def _payload(key="retry_key_001", amount="1000.00"):
    return {
        "academic_year": "2026-2027",
        "student_id": 1,
        "fee_type": "Monthly Fee",
        "period": "2026-04",
        "status": "Paid",
        "amount_paid": amount,
        "payment_date": "2026-04-03",
        "payment_mode": "Cash",
        "idempotency_key": key,
    }


@pytest.mark.parametrize("errno", [1213, 9007])
def test_e19_02_retries_1213_and_9007_and_preserves_idempotency(fee_retry_env, errno):
    client, conn, monkeypatch = fee_retry_env
    stats = {"attempts": 0, "commits": 0, "rollbacks": 0, "closes": 0}

    def _get_conn(_db):
        stats["attempts"] += 1
        fail_err = errno if stats["attempts"] == 1 else None
        return _FakeConn(conn, fail_on_insert_errno=fail_err, stats=stats)

    monkeypatch.setattr(database, "get_connection_by_name", _get_conn)

    r = client.put("/fees/student-payments", json=_payload("k_retry_ok"))
    assert r.status_code == 200
    assert stats == {"attempts": 2, "commits": 1, "rollbacks": 1, "closes": 2}
    assert conn.execute("SELECT COUNT(*) FROM fee_payments").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM fee_receipt_sources").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM fee_audit_logs WHERE action='RECORD_PAYMENT'").fetchone()[0] == 1

    # Replay same key -> 200 idempotent, still 1 row
    r_replay = client.put("/fees/student-payments", json=_payload("k_retry_ok"))
    assert r_replay.status_code == 200
    assert r_replay.json()["payment_id"] == r.json()["payment_id"]
    assert conn.execute("SELECT COUNT(*) FROM fee_payments").fetchone()[0] == 1

    # Mismatched payload with same key -> 409, no retry
    bad = dict(_payload("k_retry_ok"), payment_mode="UPI")
    r_mismatch = client.put("/fees/student-payments", json=bad)
    assert r_mismatch.status_code == 409


@pytest.mark.parametrize("errno", [1205, 2006, 2013])
def test_e19_02_never_retries_1205_2006_2013(fee_retry_env, errno):
    client, conn, monkeypatch = fee_retry_env
    stats = {"attempts": 0, "commits": 0, "rollbacks": 0, "closes": 0}

    def _get_conn(_db):
        stats["attempts"] += 1
        return _FakeConn(conn, fail_on_insert_errno=errno, stats=stats)

    monkeypatch.setattr(database, "get_connection_by_name", _get_conn)
    r = client.put("/fees/student-payments", json=_payload(f"k_noretry_{errno}"))
    assert r.status_code == 503
    assert stats["attempts"] == 1
    assert stats["rollbacks"] == 1
    assert stats["commits"] == 0
    assert conn.execute("SELECT COUNT(*) FROM fee_payments").fetchone()[0] == 0


def test_e19_02_never_retries_commit_or_rollback_failure_and_respects_max(fee_retry_env):
    client, conn, monkeypatch = fee_retry_env

    # 1. Commit failure (2013 during commit) -> 0 retries, 503
    stats_c = {"attempts": 0, "commits": 0, "rollbacks": 0, "closes": 0}
    monkeypatch.setattr(database, "get_connection_by_name", lambda _db: _FakeConn(conn, fail_on_commit_errno=2013, stats=stats_c) if not stats_c.__setitem__("attempts", stats_c["attempts"] + 1) else None)
    assert client.put("/fees/student-payments", json=_payload("k_commit_fail")).status_code == 503
    assert stats_c["attempts"] == 1

    # 2. Rollback failure during 1213 -> 0 retries, 503
    stats_r = {"attempts": 0, "commits": 0, "rollbacks": 0, "closes": 0}
    monkeypatch.setattr(database, "get_connection_by_name", lambda _db: _FakeConn(conn, fail_on_insert_errno=1213, fail_rollback=True, stats=stats_r) if not stats_r.__setitem__("attempts", stats_r["attempts"] + 1) else None)
    assert client.put("/fees/student-payments", json=_payload("k_rb_fail")).status_code == 503
    assert stats_r["attempts"] == 1

    # 3. Exhausted max_attempts=3 on repeated 1213 -> 3 attempts, 503
    stats_m = {"attempts": 0, "commits": 0, "rollbacks": 0, "closes": 0}
    monkeypatch.setattr(database, "get_connection_by_name", lambda _db: _FakeConn(conn, fail_on_insert_errno=1213, stats=stats_m) if not stats_m.__setitem__("attempts", stats_m["attempts"] + 1) else None)
    assert client.put("/fees/student-payments", json=_payload("k_max_fail")).status_code == 503
    assert stats_m["attempts"] == 3
    assert stats_m["rollbacks"] == 3
