"""Regression tests for E04-1 (class-scoped fee loading) and E04-4 (single-staff salary components)."""

import json
import os
import re
import sqlite3
import sys
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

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

import main  # noqa: E402
import routers.fees as fees_router  # noqa: E02
import routers.salary as salary_router  # noqa: E402
import services.fee_ledger as fee_ledger  # noqa: E402


class _CursorWrapper:
    def __init__(self, cur, dictionary=False):
        self._cur = cur
        self._dictionary = dictionary
        self.lastrowid = None
        self.rowcount = 0

    def execute(self, query, params=()):
        q = query.replace("%s", "?")
        q = re.sub(r"\s+FOR\s+(UPDATE|SHARE)\b", "", q, flags=re.IGNORECASE)
        q = re.sub(r"ON\s+DUPLICATE\s+KEY\s+UPDATE", "ON CONFLICT(staff_key, payroll_month, payroll_year) DO UPDATE SET", q, flags=re.IGNORECASE)
        q = re.sub(r"VALUES\((\w+)\)", r"excluded.\1", q)
        def _conv(p):
            if isinstance(p, Decimal):
                return str(p)
            if isinstance(p, datetime):
                return p.isoformat(sep=" ")
            if isinstance(p, date):
                return p.isoformat()
            return p
        if isinstance(params, dict):
            clean_params = {k: _conv(v) for k, v in params.items()}
        elif isinstance(params, list):
            clean_params = [_conv(v) for v in params]
        else:
            clean_params = tuple(_conv(v) for v in params)
        self._cur.execute(q, clean_params)
        self.lastrowid = self._cur.lastrowid
        self.rowcount = self._cur.rowcount

    def fetchone(self):
        row = self._cur.fetchone()
        if row is None:
            return None
        return dict(row) if self._dictionary else tuple(row)

    def fetchall(self):
        rows = self._cur.fetchall()
        return [dict(r) for r in rows] if self._dictionary else [tuple(r) for r in rows]

    def close(self):
        self._cur.close()


class _ConnWrapper:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self, dictionary=False):
        return _CursorWrapper(self._conn.cursor(), dictionary=dictionary)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()


def _parse_money_fields(row):
    for k in ("amount_paid", "amount", "principal", "late_fee", "before_credit", "before_due",
              "gross_salary", "total_deductions", "net_salary"):
        if k in row and row[k] is not None and not isinstance(row[k], Decimal):
            row[k] = Decimal(str(row[k]))
    for k in ("payment_date", "effective_date", "deadline"):
        if k in row and isinstance(row[k], str):
            row[k] = date.fromisoformat(row[k])
    return row


class _TypedCursorWrapper(_CursorWrapper):
    def fetchone(self):
        row = super().fetchone()
        return _parse_money_fields(row) if isinstance(row, dict) else row

    def fetchall(self):
        rows = super().fetchall()
        return [_parse_money_fields(r) if isinstance(r, dict) else r for r in rows]


class _TypedConnWrapper(_ConnWrapper):
    def cursor(self, dictionary=False):
        return _TypedCursorWrapper(self._conn.cursor(), dictionary=dictionary)


@pytest.fixture
def fee_env(monkeypatch, tmp_path):
    db_file = tmp_path / "e04_fee.sqlite"
    conn = sqlite3.connect(str(db_file), check_same_thread=False)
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
            status TEXT NOT NULL
        );
        CREATE TABLE fee_receipt_sources (
            payment_id INTEGER PRIMARY KEY,
            student_id INTEGER NOT NULL,
            academic_year TEXT NOT NULL,
            head_id INTEGER NOT NULL,
            request_key TEXT,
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
        """
    )

    heads = [
        {"head_id": 1, "name": "Monthly Fee", "system_code": "MONTHLY_FEE", "frequency": "monthly", "is_active": True, "due_day": 5, "late_fee": 50},
        {"head_id": 2, "name": "Advance Payment", "system_code": "ADVANCE_PAYMENT", "frequency": "one_time", "is_active": True, "due_day": None, "late_fee": None},
    ]
    conn.execute("INSERT INTO school_settings (setting_key, setting_value) VALUES (?, ?)", ("fee_heads:2026-2027", json.dumps(heads)))
    conn.execute("INSERT INTO fee_structure (class_name, fee_type, amount, academic_year) VALUES ('1', 'Monthly Fee', '1000.00', '2026-2027')")
    conn.execute("INSERT INTO fee_structure (class_name, fee_type, amount, academic_year) VALUES ('2', 'Monthly Fee', '1200.00', '2026-2027')")

    # Students in Class 1:
    # 1: no payments (late fines on past months)
    # 2: fully paid April + May + fine waiver on June
    # 3: partial payment on April + advance payment
    # 4: historical payment without fee_receipt_sources
    # Student in Class 2:
    # 5: different class
    students = [
        (1, "NoPay", "A1", "1", "A"),
        (2, "FullPay", "A2", "1", "A"),
        (3, "PartialAdv", "A3", "1", "B"),
        (4, "HistRec", "A4", "1", "A"),
        (5, "OtherClass", "A5", "2", "A"),
    ]
    for sid, name, adm, cls, sec in students:
        conn.execute("INSERT INTO student_details (student_id, full_name) VALUES (?, ?)", (sid, name))
        conn.execute("INSERT INTO student_personal_details (student_id, admission_no, class, section) VALUES (?, ?, ?, ?)", (sid, adm, cls, sec))

    # Payments & obligations
    conn.execute("INSERT INTO fee_obligations (obligation_id, student_id, academic_year, head_id, period_key, class_key, effective_date, deadline, principal, late_fee) VALUES (1, 2, '2026-2027', 1, '2026-04', '1', '2026-04-01', '2026-04-05', '1000.00', '50.00')")
    conn.execute("INSERT INTO fee_payments (payment_id, student_id, student_name, class_name, fee_type, fee_period, amount_paid, payment_date, payment_mode, status) VALUES (10, 2, 'FullPay', '1', 'Monthly Fee', '2026-04', '1000.00', '2026-04-03', 'Cash', 'Paid')")
    conn.execute("INSERT INTO fee_receipt_sources (payment_id, student_id, academic_year, head_id) VALUES (10, 2, '2026-2027', 1)")
    conn.execute("INSERT INTO fee_allocations (payment_id, obligation_id, amount, kind, effective_date, before_credit, before_due) VALUES (10, 1, '1000.00', 'direct', '2026-04-03', '1000.00', '1000.00')")
    conn.execute("INSERT INTO fee_fine_waivers (student_id, academic_year, fee_type, fee_period, reason) VALUES (2, '2026-2027', 'Monthly Fee', '2026-06', 'Waived')")

    # Student 3: partial + advance
    conn.execute("INSERT INTO fee_obligations (obligation_id, student_id, academic_year, head_id, period_key, class_key, effective_date, deadline, principal, late_fee) VALUES (2, 3, '2026-2027', 1, '2026-04', '1', '2026-04-01', '2026-04-05', '1000.00', '50.00')")
    conn.execute("INSERT INTO fee_payments (payment_id, student_id, student_name, class_name, fee_type, fee_period, amount_paid, payment_date, payment_mode, status) VALUES (11, 3, 'PartialAdv', '1', 'Monthly Fee', '2026-04', '400.00', '2026-04-04', 'UPI', 'Partial')")
    conn.execute("INSERT INTO fee_receipt_sources (payment_id, student_id, academic_year, head_id) VALUES (11, 3, '2026-04' || '', 1)")
    conn.execute("UPDATE fee_receipt_sources SET academic_year = '2026-2027' WHERE payment_id = 11")
    conn.execute("INSERT INTO fee_allocations (payment_id, obligation_id, amount, kind, effective_date, before_credit, before_due) VALUES (11, 2, '400.00', 'direct', '2026-04-04', '400.00', '1000.00')")
    conn.execute("INSERT INTO fee_payments (payment_id, student_id, student_name, class_name, fee_type, fee_period, amount_paid, payment_date, payment_mode, status) VALUES (12, 3, 'PartialAdv', '1', 'Advance Payment', 'ALL:2026-2027', '1500.00', '2026-04-10', 'Online', 'Paid')")
    conn.execute("INSERT INTO fee_receipt_sources (payment_id, student_id, academic_year, head_id) VALUES (12, 3, '2026-2027', 2)")

    # Student 4: legacy/historical payment without fee_receipt_sources
    conn.execute("INSERT INTO fee_payments (payment_id, student_id, student_name, class_name, fee_type, fee_period, amount_paid, payment_date, payment_mode, status) VALUES (13, 4, 'HistRec', '1', 'Monthly Fee', '2026-04', '1000.00', '2026-04-02', 'Cash', 'Paid')")

    # Student 5: Class 2
    conn.execute("INSERT INTO fee_payments (payment_id, student_id, student_name, class_name, fee_type, fee_period, amount_paid, payment_date, payment_mode, status) VALUES (14, 5, 'OtherClass', '2', 'Monthly Fee', '2026-04', '1200.00', '2026-04-02', 'Cash', 'Paid')")
    conn.execute("INSERT INTO fee_receipt_sources (payment_id, student_id, academic_year, head_id) VALUES (14, 5, '2026-2027', 1)")
    conn.commit()

    monkeypatch.setattr(fees_router, "_today", lambda: date(2026, 7, 15))
    monkeypatch.setattr(fees_router, "_WAIVER_TABLE_READY", True)

    wrapper = _TypedConnWrapper(conn)
    cur = wrapper.cursor(dictionary=True)
    yield cur, monkeypatch
    cur.close()
    conn.close()


def test_e04_1_class_scoped_parity_and_empty_class(fee_env):
    cur, monkeypatch = fee_env

    # Full school baseline filtered to Class 1
    full_school = fees_router._school(cur, "2026-2027")
    baseline_class_1 = {s["student_id"]: s["summary"] for s in full_school if s["class_key"] == "1"}

    # Spy on ledger_rows to confirm only Class 1 student_ids are requested
    seen_calls = []
    orig_ledger_rows = fee_ledger.ledger_rows

    def _spy_ledger_rows(c, year, sid=None, student_ids=None):
        seen_calls.append(student_ids)
        return orig_ledger_rows(c, year, sid=sid, student_ids=student_ids)

    monkeypatch.setattr(fee_ledger, "ledger_rows", _spy_ledger_rows)

    scoped_class_1 = {s["student_id"]: s["summary"] for s in fees_router._school(cur, "2026-2027", class_key="1")}
    assert seen_calls == [[1, 2, 3, 4]]
    assert scoped_class_1 == baseline_class_1
    for sid in (1, 2, 3, 4):
        for k, v in baseline_class_1[sid].items():
            assert scoped_class_1[sid][k] == v

    # Empty class returns [] and never invokes ledger_rows
    seen_calls.clear()
    assert fees_router._school(cur, "2026-2027", class_key="99") == []
    assert seen_calls == []


@pytest.fixture
def salary_env(monkeypatch, tmp_path):
    db_file = tmp_path / "e04_salary.sqlite"
    conn = sqlite3.connect(str(db_file), check_same_thread=False)
    conn.row_factory = sqlite3.Row

    conn.executescript(
        """
        CREATE TABLE salary_heads (
            head_id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT UNIQUE NOT NULL,
            name TEXT UNIQUE NOT NULL,
            component_type TEXT NOT NULL,
            description TEXT,
            is_active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE salary_staff_components (
            component_id INTEGER PRIMARY KEY AUTOINCREMENT,
            staff_key TEXT NOT NULL,
            head_id INTEGER NOT NULL,
            amount TEXT NOT NULL,
            UNIQUE (staff_key, head_id)
        );
        CREATE TABLE salary_payments (
            payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            staff_key TEXT NOT NULL,
            payroll_month INTEGER NOT NULL,
            payroll_year INTEGER NOT NULL,
            gross_salary TEXT NOT NULL,
            total_deductions TEXT NOT NULL,
            net_salary TEXT NOT NULL,
            payment_date TEXT,
            payment_mode TEXT,
            reference_no TEXT,
            remarks TEXT,
            breakdown TEXT,
            status TEXT NOT NULL,
            UNIQUE (staff_key, payroll_month, payroll_year)
        );
        CREATE TABLE salary_audit_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor TEXT,
            action TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_key TEXT,
            details TEXT
        );
        """
    )
    conn.execute("INSERT INTO salary_heads (head_id, code, name, component_type) VALUES (1, 'basic_pay', 'Basic Pay', 'earning')")
    conn.execute("INSERT INTO salary_heads (head_id, code, name, component_type) VALUES (2, 'hra', 'HRA', 'earning')")
    conn.execute("INSERT INTO salary_heads (head_id, code, name, component_type) VALUES (3, 'pf', 'PF', 'deduction')")

    # Teacher 1: Basic 30000 + HRA 5000 - PF 2000 = Net 33000
    # Teacher 2: Basic 20000
    # Teacher 3: no components
    conn.execute("INSERT INTO salary_staff_components (staff_key, head_id, amount) VALUES ('teacher_1', 1, '30000.00'), ('teacher_1', 2, '5000.00'), ('teacher_1', 3, '2000.00')")
    conn.execute("INSERT INTO salary_staff_components (staff_key, head_id, amount) VALUES ('teacher_2', 1, '20000.00')")
    conn.commit()

    @contextmanager
    def _mock_db_cursor(database="test_db", dictionary=False, autocommit=True):
        wrapper = _TypedConnWrapper(conn)
        cur = wrapper.cursor(dictionary=dictionary)
        try:
            yield cur, wrapper
            if autocommit:
                wrapper.commit()
        except Exception:
            wrapper.rollback()
            raise
        finally:
            cur.close()

    monkeypatch.setattr(salary_router, "db_cursor", _mock_db_cursor)
    monkeypatch.setattr(salary_router, "_TABLES_READY", True)
    monkeypatch.setattr(
        salary_router,
        "_load_staff",
        lambda cur: [
            {"staff_key": "teacher_1", "full_name": "Priya", "section": "teaching", "post": "TGT", "department": "Teaching"},
            {"staff_key": "teacher_2", "full_name": "Rohan", "section": "teaching", "post": "PRT", "department": "Teaching"},
            {"staff_key": "teacher_3", "full_name": "Meera", "section": "teaching", "post": "PRT", "department": "Teaching"},
        ],
    )
    monkeypatch.setattr(salary_router, "india_today", lambda: date(2026, 8, 31))

    active_user = {"current": {"id": 1, "username": "admin@test.local", "role": "admin", "name": "Admin", "avatar": "AD"}}
    monkeypatch.setattr(main, "get_authenticated_user", lambda auth=None, cookie=None: active_user["current"])

    @contextmanager
    def _noop_lifespan(app):
        yield

    monkeypatch.setattr(main.app.router, "lifespan_context", lambda app: _noop_lifespan(app))
    conn.execute("CREATE TABLE IF NOT EXISTS school_settings(setting_key TEXT PRIMARY KEY,setting_value TEXT)")
    conn.execute("INSERT INTO school_settings(setting_key,setting_value) VALUES ('academic_year','2026-2027');")
    conn.commit()
    yield TestClient(main.app, headers={"X-Academic-Session-Revision":"0"}), conn, active_user, monkeypatch
    conn.close()


def test_e04_4_single_staff_component_loading_and_bulk(salary_env):
    client, conn, active_user, monkeypatch = salary_env

    # Ensure _load_components (bulk loader) is NOT called by PUT /salary/payroll
    def _forbid_bulk_components(_cur):
        raise AssertionError("_load_components must not be called for single-staff PUT /salary/payroll")

    monkeypatch.setattr(salary_router, "_load_components", _forbid_bulk_components)

    # Individual payment save
    r1 = client.put(
        "/salary/payroll",
        json={
            "staff_key": "teacher_1",
            "period": "2026-08",
            "status": "Paid",
            "payment_date": "2026-08-31",
            "payment_mode": "Bank Transfer",
        },
    )
    assert r1.status_code == 200
    row = conn.execute("SELECT gross_salary, total_deductions, net_salary FROM salary_payments WHERE staff_key = 'teacher_1'").fetchone()
    assert (Decimal(row[0]), Decimal(row[1]), Decimal(row[2])) == (Decimal("35000.00"), Decimal("2000.00"), Decimal("33000.00"))

    # Snapshot preservation & duplicate-payment protection: second PUT updates details, keeps amounts & 1 row
    r_dup = client.put(
        "/salary/payroll",
        json={
            "staff_key": "teacher_1",
            "period": "2026-08",
            "status": "Paid",
            "payment_date": "2026-08-30",
            "payment_mode": "UPI",
            "remarks": "Updated mode",
        },
    )
    assert r_dup.status_code == 200
    assert conn.execute("SELECT COUNT(*) FROM salary_payments WHERE staff_key = 'teacher_1'").fetchone()[0] == 1
    row_after = conn.execute("SELECT net_salary, payment_mode FROM salary_payments WHERE staff_key = 'teacher_1'").fetchone()
    assert (Decimal(row_after[0]), row_after[1]) == (Decimal("33000.00"), "UPI")

    # Missing staff_key -> 404
    assert client.put("/salary/payroll", json={"staff_key": "teacher_999", "period": "2026-08", "status": "Paid", "payment_date": "2026-08-31", "payment_mode": "Cash"}).status_code == 404

    # Employee with no components -> 400
    assert client.put("/salary/payroll", json={"staff_key": "teacher_3", "period": "2026-08", "status": "Paid", "payment_date": "2026-08-31", "payment_mode": "Cash"}).status_code == 400

    # Authorization failure for staff role -> 403
    active_user["current"] = {"id": 3, "username": "staff@test.local", "role": "staff", "name": "Staff", "avatar": "ST"}
    assert client.put("/salary/payroll", json={"staff_key": "teacher_2", "period": "2026-08", "status": "Paid", "payment_date": "2026-08-31", "payment_mode": "Cash"}).status_code == 403

    # Restore bulk loader & admin to verify bulk disburse still pays teacher_2 and skips teacher_1/teacher_3
    active_user["current"] = {"id": 1, "username": "admin@test.local", "role": "admin", "name": "Admin", "avatar": "AD"}
    monkeypatch.undo()
    # Restore the isolated authentication fixture after clearing the temporary patches.
    monkeypatch.setattr(main, "get_authenticated_user", lambda auth=None, cookie=None: active_user["current"])
    monkeypatch.setattr(salary_router, "_TABLES_READY", True)
    monkeypatch.setattr(
        salary_router,
        "_load_staff",
        lambda cur: [
            {"staff_key": "teacher_1", "full_name": "Priya", "section": "teaching", "post": "TGT", "department": "Teaching"},
            {"staff_key": "teacher_2", "full_name": "Rohan", "section": "teaching", "post": "PRT", "department": "Teaching"},
            {"staff_key": "teacher_3", "full_name": "Meera", "section": "teaching", "post": "PRT", "department": "Teaching"},
        ],
    )
    monkeypatch.setattr(salary_router, "india_today", lambda: date(2026, 8, 31))
    monkeypatch.setattr(salary_router, "db_cursor", lambda database="test_db", dictionary=False, autocommit=True: _mock_db_cursor_for_bulk(conn))

    r_bulk = client.post("/salary/disburse", json={"period": "2026-08", "payment_date": "2026-08-31", "payment_mode": "Cash"})
    assert r_bulk.status_code == 200
    assert r_bulk.json()["paid"] == 1
    assert r_bulk.json()["skipped"] == 1
    assert r_bulk.json()["total"] == 20000.0


@contextmanager
def _mock_db_cursor_for_bulk(conn):
    wrapper = _TypedConnWrapper(conn)
    cur = wrapper.cursor(dictionary=True)
    try:
        yield cur, wrapper
        wrapper.commit()
    except Exception:
        wrapper.rollback()
        raise
    finally:
        cur.close()
