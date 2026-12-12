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

admin_request = Request({"type":"http","state":{"user":{"role":"admin"}}, "headers":[(b"x-academic-session-revision",b"0")]})


@pytest.mark.parametrize("payments,pending,overdue", [
    ([], 1200, 200), ([25], 1175, 175), ([25, 75], 1100, 100),
    ([150, 50], 1000, 0),
])
def test_installment_accounting(payments, pending, overdue, fee_db, monkeypatch):
    monkeypatch.setattr(fees, "_today", lambda: date(2026, 5, 2))
    for index, amount in enumerate(payments):
        fees.update_student_fee_payment(FeePaymentUpdate(student_id=1, fee_type="Tuition",
            academic_year="2026-2027",period="2026-04",status="Partial",amount_paid=amount,
            payment_date="2026-04-01",idempotency_key=f"fixture-{index}"), request=admin_request)
    result=fees.get_student_payment_history(1,"2026-2027")["summary"]
    assert (result["total_fee"],result["paid_amount"],result["pending_amount"],result["overdue_amount"],
            result["transactions"]) == (1200,sum(payments),pending,overdue,len(payments))


@pytest.mark.parametrize("change", [dict(status="Pending"), dict(waive_fine=True)])
def test_collection_role_restricted_to_collection(change):
    request = Request({"type": "http", "state": {"user": {"role": "staff"}}})
    fields = dict(student_id=1, fee_type="Tuition", academic_year="2026-2027",
                  period="2026-04", status="Paid", idempotency_key="restricted")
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
        if router is teachers:
            db.execute("CREATE TABLE staff_employees (teacher_id INTEGER, category TEXT)")
            db.execute("INSERT INTO staff_employees VALUES (1,'teaching')")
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


@pytest.fixture
def fee_db(monkeypatch):
    """Exercise the payment writer, statement replay and history on isolated SQLite."""
    db = sqlite3.connect(":memory:", detect_types=sqlite3.PARSE_DECLTYPES)
    db.row_factory = sqlite3.Row
    db.create_function("LOCATE", 2, lambda needle, value: (value or "").find(needle) + 1)
    db.executescript("""
        CREATE TABLE student_details(student_id INTEGER PRIMARY KEY,full_name TEXT);
        CREATE TABLE student_personal_details(student_id INTEGER, class TEXT);
        CREATE TABLE school_settings(setting_key TEXT PRIMARY KEY, setting_value TEXT);
        INSERT INTO school_settings(setting_key,setting_value) VALUES ('academic_year','2026-2027');
        CREATE TABLE fee_structure(fee_id INTEGER, class_name TEXT, academic_year TEXT, fee_type TEXT, amount NUMERIC);
        CREATE TABLE fee_fine_waivers(student_id INTEGER, academic_year TEXT, fee_type TEXT, fee_period TEXT);
        CREATE TABLE fee_audit_logs(audit_id INTEGER PRIMARY KEY,event_utc TEXT,action TEXT,entity_id INTEGER,actor_id INTEGER,actor_name TEXT,actor_role TEXT,student_id INTEGER,payment_id INTEGER,academic_year TEXT,previous_values TEXT,updated_values TEXT,reason TEXT);
        CREATE TABLE fee_receipt_sources(payment_id INTEGER PRIMARY KEY,student_id INTEGER,academic_year TEXT,head_id INTEGER,request_key TEXT UNIQUE,request_fingerprint TEXT);
        CREATE TABLE fee_obligations(obligation_id INTEGER PRIMARY KEY,student_id INTEGER,academic_year TEXT,head_id INTEGER,period_key TEXT,class_key TEXT,effective_date DATE,deadline DATE,principal NUMERIC,late_fee NUMERIC);
        CREATE TABLE fee_allocations(allocation_id INTEGER PRIMARY KEY,payment_id INTEGER,obligation_id INTEGER,amount NUMERIC,kind TEXT,effective_date DATE,actor TEXT,reason TEXT,request_key TEXT,before_credit NUMERIC,before_due NUMERIC);
        CREATE TABLE fee_payments(payment_id INTEGER PRIMARY KEY, student_id INTEGER, student_name TEXT,
            class_name TEXT, fee_type TEXT, fee_period TEXT, amount_paid NUMERIC, payment_date DATE,
            payment_mode TEXT, status TEXT, remarks TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        INSERT INTO student_details VALUES (1,'QA');
        INSERT INTO student_personal_details VALUES (1,'8');
        INSERT INTO school_settings VALUES ('fee_heads:2026-2027','[{"head_id":1,"name":"Tuition","frequency":"monthly","due_day":1}]');
        INSERT INTO fee_structure VALUES (1,'8','2026-2027','Tuition',100);
    """)

    class Cursor:
        def execute(self, sql, params=()):
            sql = sql.replace("%s", "?").replace(" FOR UPDATE", "")
            sql = sql.replace("UTC_TIMESTAMP(6)", "CURRENT_TIMESTAMP")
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
    monkeypatch.setattr(fees, "_today", lambda: date(2026, 5, 1))
    yield db
    db.close()


def test_payment_and_retry_persistence(fee_db):
    db=fee_db
    base = dict(student_id=1, fee_type="Tuition", period="2026-04", academic_year="2026-2027")
    first = FeePaymentUpdate(**base, status="Partial", amount_paid=150, idempotency_key="qa-first")
    try:
        paid = fees.update_student_fee_payment(first, request=admin_request)
        assert fees.update_student_fee_payment(first, request=admin_request)["payment_id"] == paid["payment_id"]
        second = FeePaymentUpdate(**(base | {"period": "2026-05"}), status="Paid",idempotency_key="qa-second")
        assert fees.update_student_fee_payment(second, request=admin_request)["amount_paid"] == 50
        history = fees.get_student_payment_history(student_id=1, academic_year="2026-2027")
        assert len(history["payments"]) == 2
        assert history["summary"]["pending_amount"] == 1000
        assert db.execute("SELECT SUM(amount_paid) FROM fee_payments").fetchone()[0] == 200
    finally:
        db.close()


def test_advance_dates_and_fifo(fee_db,monkeypatch):
    fields=dict(student_id=1,fee_type="Tuition",academic_year="2026-2027",period="2026-04",status="Partial")
    monkeypatch.setattr(fees,"_today",lambda:date(2026,4,30))
    first=fees.update_student_fee_payment(FeePaymentUpdate(**fields,amount_paid=160,idempotency_key="one"), request=admin_request)
    second=fees.update_student_fee_payment(FeePaymentUpdate(**fields,amount_paid=80,idempotency_key="two"), request=admin_request)
    def state():
        return fees.get_student_payment_history(1,"2026-2027")
    assert [o["status"] for o in state()["schedule"][:4]]==["Paid","Advance","Partial Advance","Upcoming"]
    assert state()["summary"]["advance_balance"]==140
    monkeypatch.setattr(fees,"_today",lambda:date(2026,5,1))
    fees.reconcile()
    may=[a for a in state()["allocations"] if a["period_key"]=="2026-05"]
    assert [(a["payment_id"],a["amount"]) for a in may]==[(first["payment_id"],60),(second["payment_id"],40)]
    monkeypatch.setattr(fees,"_today",lambda:date(2026,6,2))
    fees.reconcile()
    fees.reconcile()
    result=state()
    assert result["summary"]["advance_balance"]==0
    assert result["summary"]["outstanding"]==60
    assert result["schedule"][2]["status"]=="Overdue"
    assert result["summary"]["transactions"]==2
    assert {p["payment_date"] for p in result["payments"]}=={date(2026,4,30)}


def test_settled_price_preserved(fee_db,monkeypatch):
    monkeypatch.setattr(fees,"_today",lambda:date(2026,4,10))
    fees.update_student_fee_payment(FeePaymentUpdate(student_id=1,fee_type="Tuition",
        academic_year="2026-2027",period="2026-04",status="Partial",amount_paid=250,idempotency_key="price"), request=admin_request)
    fee_db.execute("UPDATE fee_structure SET amount=125")
    result=fees.get_student_payment_history(1,"2026-2027")
    assert result["schedule"][0]["amount"]==100
    assert result["schedule"][1]["advance_applied"]==125
    assert result["schedule"][2]["advance_applied"]==25


def test_december_coverage_is_credit_until_january(fee_db, monkeypatch):
    monkeypatch.setattr(fees, "_today", lambda: date(2026, 12, 31))
    fees.update_student_fee_payment(FeePaymentUpdate(
        student_id=1, fee_type="Tuition", academic_year="2026-2027", period="2026-12",
        status="Partial", amount_paid="1100.00", idempotency_key="december",
    ), request=admin_request)
    def history():
        return fees.get_student_payment_history(1,"2026-2027")
    def assert_totals(expected):
        summary = history()["summary"]
        assert tuple(summary[k] for k in ("total_fee","paid_amount","advance_balance","pending_amount","outstanding","transactions"))==expected
    assert_totals((1200,900,200,100,0,1))
    assert [o["status"] for o in history()["schedule"]]==["Paid"]*9+["Advance","Advance","Upcoming"]
    fees.reconcile()
    assert_totals((1200,900,200,100,0,1))
    monkeypatch.setattr(fees, "_today", lambda: date(2027, 1, 1))
    fees.reconcile()
    assert_totals((1200,1000,100,100,0,1))
    january=history()["schedule"][9]
    assert january["payment_date"]==date(2026,12,31)
    assert january["settlement_dates"]==[date(2027,1,1)]


def test_collection_rollback_reuses_same_intent(fee_db, monkeypatch):
    payment = FeePaymentUpdate(student_id=1, academic_year="2026-2027", fee_type="Tuition",
                               period="2026-04", status="Partial", amount_paid="250",
                               remarks="Family payment", idempotency_key="after-rollback")
    def reject_audit(*args, **kwargs):
        raise RuntimeError("injected write failure")
    with monkeypatch.context() as patch:
        patch.setattr(fees, "_log_fee_audit", reject_audit)
        with pytest.raises(RuntimeError, match="injected write failure"):
            fees.update_student_fee_payment(payment, request=admin_request)
    for table in ("fee_payments", "fee_receipt_sources", "fee_allocations", "fee_audit_logs"):
        assert fee_db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    receipt = fees.update_student_fee_payment(payment, request=admin_request)
    assert fees.update_student_fee_payment(payment, request=admin_request) == receipt
    with pytest.raises(HTTPException) as conflict:
        fees.update_student_fee_payment(payment.model_copy(update={"student_name": "Changed payer"}), request=admin_request)
    assert conflict.value.status_code == 409
    assert fee_db.execute("SELECT remarks FROM fee_payments").fetchone()[0] == "Family payment"


@pytest.mark.parametrize("key", [None, "", "  "])
def test_payment_key_required(key):
    with pytest.raises(ValidationError):
        FeePaymentUpdate(student_id=1, academic_year="2026-2027", fee_type="Tuition",
                         period="2026-04", status="Paid", idempotency_key=key)
