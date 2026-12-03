from datetime import date
from pathlib import Path
import sys

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "admin/backend"))
from models.fee import FeePaymentUpdate
from models.timetable import Timetable
from models.transport import TransportVehicle
from models.teacher import Teacher
from routers import fees
from contextlib import contextmanager
import sqlite3
from decimal import Decimal
from fastapi.testclient import TestClient
from main import app
from routers import students, teachers


@pytest.mark.parametrize("payments,pending,overdue", [
    ([], 1200, 200), ([25], 1175, 175), ([25, 75], 1100, 100),
    ([150, 50], 1000, 0),
])
def test_installment_accounting(payments, pending, overdue):
    head = dict(frequency="monthly", name="Tuition", amount=100, due_day=1)
    records = {}
    if payments:
        records["tuition", "2026-04"] = dict(
            amount=sum(payments), payment_date=date(2026, 4, 1),
            remarks=None, payment_mode="Cash",
            transactions=[dict(amount_paid=p, payment_date=date(2026, 4, 1)) for p in payments],
        )
    result = fees._student_position([head], "2026-2027", 2026, records, None, date(2026, 5, 2))
    assert (result["total"], result["paid"], result["pending"], result["overdue"],
            result["transactions"]) == (1200, sum(payments), pending, overdue, len(payments))


@pytest.mark.parametrize("change", [dict(status="Pending"), dict(waive_fine=True)])
def test_collection_role_restricted_to_collection(change):
    request = Request({"type": "http", "state": {"user": {"role": "staff"}}})
    fields = dict(student_id=1, fee_type="Tuition", academic_year="2026-2027",
                  period="2026-04", status="Paid")
    with pytest.raises(HTTPException) as exc:
        fees.update_student_fee_payment(FeePaymentUpdate(**(fields | change)), request)
    assert exc.value.status_code == 403


@pytest.mark.parametrize("change", [dict(day_of_week="Unknown"), dict(end_time="09:00"),
                                    dict(start_time="25:00"), dict(period_number=0)])
def test_invalid_slot(change):
    slot = dict(class_name="1", section="A", period_number=1, subject="Art",
                day_of_week="Monday", start_time="09:00", end_time="10:00")
    assert Timetable(**slot).period_number == 1
    with pytest.raises(ValidationError):
        Timetable(**(slot | change))


def test_vehicle_capacity():
    with pytest.raises(ValidationError):
        TransportVehicle(vehicle_number="QA", model_name="Bus", capacity=-1, route_name="QA")


@pytest.mark.parametrize("router,parent,key,history,history_key,value,delete", [
    (students, "student_details", "student_id", "fee_payments", "student_id", 1, students.delete_student),
    (teachers, "teacher_details", "teacher_id", "salary_payments", "staff_key", "teacher_1", teachers.delete_teacher),
])
def test_delete_preserves_history(monkeypatch, router, parent, key, history, history_key, value, delete):
    with sqlite3.connect(":memory:") as db:
        db.execute(f"CREATE TABLE {parent} ({key} INTEGER PRIMARY KEY)")
        db.execute(f"CREATE TABLE {history} ({history_key})")
        db.execute(f"INSERT INTO {parent} VALUES (1)")
        db.execute(f"INSERT INTO {history} VALUES (?)", (value,))
        db.commit()

        class Cursor:
            def execute(self, sql, params):
                self.result = db.execute(sql.replace("%s", "?"), params)

            def fetchone(self):
                return self.result.fetchone()

        @contextmanager
        def connection(**options):
            with db:
                yield Cursor(), db

        monkeypatch.setattr(router, "db_cursor", connection)
        with pytest.raises(HTTPException) as exc:
            delete(1)
        assert exc.value.status_code == 409
        assert db.execute(f"SELECT * FROM {parent}").fetchall() == [(1,)]
        assert db.execute(f"SELECT * FROM {history}").fetchall() == [(value,)]


def test_fee_route_requires_authentication():
    response = TestClient(app).get("/fees/overview")
    assert response.status_code == 401


@pytest.mark.parametrize("amount", [-1, 0, 0.001])
def test_invalid_payment_precision(amount):
    with pytest.raises(ValidationError):
        FeePaymentUpdate(student_id=1, fee_type="Tuition", period="2026-04",
                         academic_year="2026-2027", status="Partial", amount_paid=amount)


def test_invalid_teacher_fields():
    with pytest.raises(ValidationError) as exc:
        Teacher.model_validate(dict(email="bad", phone="abc", cl=-1))
    fields = {error["loc"][0] for error in exc.value.errors() if error["type"] != "missing"}
    assert fields == {"phone", "email", "cl"}


@pytest.mark.parametrize("check,flag", [(fees._ensure_fee_period_column, "_FEE_PERIOD_READY"),
                                       (fees._ensure_waiver_table, "_WAIVER_TABLE_READY")])
def test_missing_schema_stops_before_mutation(check, flag, monkeypatch):
    class MissingSchema:
        def execute(self, sql):
            assert sql.strip().startswith("SELECT")

        def fetchone(self):
            return {"n": 0}

    monkeypatch.setattr(fees, flag, False)
    with pytest.raises(HTTPException) as exc:
        check(MissingSchema())
    assert exc.value.status_code == 503


def test_payment_and_retry_persistence(monkeypatch):
    """Exercise the payment writer, statement replay and history on isolated SQLite."""
    db = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES)
    db.row_factory = sqlite3.Row
    db.create_function("LOCATE", 2, lambda needle, value: (value or "").find(needle) + 1)
    db.executescript("""
        CREATE TABLE student_details(student_id INTEGER PRIMARY KEY);
        CREATE TABLE student_personal_details(student_id INTEGER, class TEXT);
        CREATE TABLE school_settings(setting_key TEXT PRIMARY KEY, setting_value TEXT);
        CREATE TABLE fee_structure(fee_id INTEGER, class_name TEXT, academic_year TEXT, fee_type TEXT, amount NUMERIC);
        CREATE TABLE fee_fine_waivers(student_id INTEGER, academic_year TEXT, fee_type TEXT, fee_period TEXT);
        CREATE TABLE fee_payments(payment_id INTEGER PRIMARY KEY, student_id INTEGER, student_name TEXT,
            class_name TEXT, fee_type TEXT, fee_period TEXT, amount_paid NUMERIC, payment_date DATE,
            payment_mode TEXT, status TEXT, remarks TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        INSERT INTO student_details VALUES (1);
        INSERT INTO student_personal_details VALUES (1,'8');
        INSERT INTO school_settings VALUES ('fee_heads:2026-2027','[{"head_id":1,"name":"Tuition","frequency":"monthly"}]');
        INSERT INTO fee_structure VALUES (1,'8','2026-2027','Tuition',100);
    """)

    class Cursor:
        def execute(self, sql, params=()):
            sql = sql.replace("%s", "?").replace(" FOR UPDATE", "")
            sql = sql.replace("NOW() - INTERVAL 4 SECOND", "datetime('now','-4 seconds')")
            sql = sql.replace("ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)",
                              "ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value")
            self.result = db.execute(sql, tuple(str(v) if isinstance(v, Decimal) else v for v in params))
            self.lastrowid = self.result.lastrowid

        def fetchone(self):
            row = self.result.fetchone()
            return dict(row) if row else None

        def fetchall(self):
            return [dict(row) for row in self.result.fetchall()]

    @contextmanager
    def connection(**options):
        with db:
            yield Cursor(), db

    monkeypatch.setattr(fees, "db_cursor", connection)
    monkeypatch.setattr(fees, "_FEE_PERIOD_READY", True)
    monkeypatch.setattr(fees, "_WAIVER_TABLE_READY", True)
    base = dict(student_id=1, fee_type="Tuition", period="2026-04", academic_year="2026-2027")
    first = FeePaymentUpdate(**base, status="Partial", amount_paid=150, idempotency_key="qa-first")
    try:
        paid = fees.update_student_fee_payment(first)
        assert fees.update_student_fee_payment(first)["payment_id"] == paid["payment_id"]
        second = FeePaymentUpdate(**(base | {"period": "2026-05"}), status="Paid")
        assert fees.update_student_fee_payment(second)["amount_paid"] == 50
        history = fees.get_student_payment_history(student_id=1, academic_year="2026-2027")
        assert len(history["payments"]) == 2
        assert history["summary"]["pending_amount"] == 1000
        assert db.execute("SELECT SUM(amount_paid) FROM fee_payments").fetchone()[0] == 200
    finally:
        db.close()
