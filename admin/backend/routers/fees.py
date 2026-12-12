"""Fee configuration, collections and student-specific settlement."""

import hashlib
import json
from mysql.connector.errors import IntegrityError
import logging
from decimal import Decimal
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query, Request

from services.academic_session import checked_year
from services import fee_ledger as ledger
from services.fee_audit import append as _log_fee_audit, clocks
from models.fee import AdvanceAdjustment, FeeHeadEdit
from database import TransientDatabaseError, db_cursor, run_transactional_with_retry
from services.fee_defaults import initialize_heads
from models.fee import FeeHeadIn, FeeOverviewQuery, FeePaymentReversalIn, FeePaymentUpdate, FeeStructureBulk, FineWaiverUpdate

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Fees"])
FREQUENCIES = {"monthly", "quarterly", "half_yearly", "yearly", "one_time"}


def _today() -> date:
    """Today's date in India (the server itself may run in UTC)."""
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


def _clean_class(value: str) -> str:
    """Store numeric classes consistently while retaining named pre-primary classes."""
    return str(value).strip().removeprefix("Class ").strip()


def _valid_year(value: str) -> str:
    try:
        return FeeOverviewQuery(academic_year=value).academic_year
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid academic year.")


def _heads_key(academic_year: str) -> str:
    """Fee heads are stored separately for every academic year."""
    return f"fee_heads:{academic_year}"


def _get_fee_heads(cursor, academic_year: str) -> list[dict]:
    cursor.execute("SELECT setting_value FROM school_settings WHERE setting_key=%s", (_heads_key(academic_year),))
    row = cursor.fetchone()
    return json.loads(row["setting_value"]) if row else []


def _save_fee_heads(cursor, academic_year: str, heads: list[dict]) -> None:
    cursor.execute(
        """INSERT INTO school_settings(setting_key, setting_value) VALUES (%s, %s)
           ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)""",
        (_heads_key(academic_year), json.dumps(heads, default=str)),
    )


@router.get("/fees/heads")
def list_fee_heads(academic_year: str | None = None):
    with db_cursor(dictionary=True) as (cursor, _):
        academic_year = checked_year(cursor, academic_year)
        return [head for head in _get_fee_heads(cursor, academic_year) if head.get("is_active", True)]


@router.post("/fees/heads")
def create_fee_head(data: FeeHeadIn, request: Request, academic_year: str | None = None):
    with db_cursor(dictionary=True) as (cursor, _):
        academic_year = checked_year(cursor, academic_year, request=request, writing=True)
        heads = initialize_heads(cursor, academic_year)
        if any(head.get("name", "").lower() == data.name.lower() for head in heads):
            raise HTTPException(status_code=400, detail="A fee head with this name already exists.")
        head_id = max((int(head.get("head_id", 0)) for head in heads), default=0) + 1
        heads.append({"head_id": head_id, "name": data.name, "frequency": data.frequency,
                      "due_day": data.due_day, "description": data.description, "is_active": True,
                      "late_fee": data.late_fee if data.frequency == "monthly" else None})
        _save_fee_heads(cursor, academic_year, heads)
        _log_fee_audit(cursor, request.state.user, "CREATE_FEE_HEAD", head_id, year=academic_year, updated=heads[-1])
        return {"head_id": head_id, "message": "Fee head created."}


@router.put("/fees/heads/{head_id}")
def update_fee_head(head_id: int, data: FeeHeadEdit, request: Request, academic_year: str | None = None):
    with db_cursor(dictionary=True) as (cursor, _):
        academic_year = checked_year(cursor, academic_year, request=request, writing=True)
        heads = initialize_heads(cursor, academic_year)
        target = next((head for head in heads if int(head.get("head_id", 0)) == head_id and head.get("is_active", True)), None)
        if not target:
            raise HTTPException(status_code=404, detail="Fee head not found.")
        if any(int(head.get("head_id", 0)) != head_id and head.get("name", "").lower() == data.name.lower() for head in heads):
            raise HTTPException(status_code=400, detail="A fee head with this name already exists.")
        if target.get("system_code") and any(getattr(data, field) != target.get(field) for field in data.model_fields_set - {"name"}):
            raise HTTPException(409, "System fee heads may only be renamed.")
        previous = target.copy()
        old_name = target["name"]
        if target.get("system_code"):
            target["name"] = data.name
        else:
            target.update(data.model_dump(exclude_unset=True))
            if target["frequency"] != "monthly":target["late_fee"]=None
        _save_fee_heads(cursor, academic_year, heads)
        if old_name != data.name:
            # Mapped receipts retain their original label and stable source head ID.
            cursor.execute("UPDATE fee_structure SET fee_type = %s WHERE fee_type = %s AND academic_year = %s",
                           (data.name, old_name, academic_year))
            _ensure_waiver_table(cursor)
            cursor.execute("UPDATE fee_fine_waivers SET fee_type = %s WHERE fee_type = %s AND academic_year = %s",
                           (data.name, old_name, academic_year))
        _log_fee_audit(cursor, request.state.user, "UPDATE_FEE_HEAD", head_id, year=academic_year, previous=previous, updated=target)
        return {"message": "Fee head updated."}


@router.delete("/fees/heads/{head_id}")
def delete_fee_head(head_id: int, academic_year: str | None = None, request: Request = None):

    user = getattr(request.state, "user", None) if request and hasattr(request, "state") else None
    if user and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only administrators can delete or deactivate fee heads.")
    actor = user.get("username") or "admin" if user else "admin"

    with db_cursor(dictionary=True, autocommit=False) as (cursor, connection):
        academic_year = checked_year(cursor, academic_year, request=request, writing=True)
        start_year = int(academic_year[:4])
        heads = initialize_heads(cursor, academic_year)
        target = next((head for head in heads if int(head.get("head_id", 0)) == head_id and head.get("is_active", True)), None)
        if not target:
            raise HTTPException(status_code=404, detail="Fee head not found.")

        if target.get("system_code"):
            raise HTTPException(409, "System fee heads cannot be removed.")
        # Check if there are payment or waiver records for this fee head in this academic year
        _ensure_fee_period_column(cursor)
        period_keys = _period_keys(start_year, academic_year)
        marks = ",".join(["%s"] * len(period_keys))
        cursor.execute(
            f"""SELECT COUNT(*) AS cnt FROM fee_payments
                WHERE fee_type = %s AND fee_period IN ({marks})""",
            (target["name"], *period_keys),
        )
        has_payments = int((cursor.fetchone() or {}).get("cnt") or 0) > 0

        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM fee_fine_waivers WHERE fee_type = %s AND academic_year = %s",
            (target["name"], academic_year),
        )
        has_waivers = int((cursor.fetchone() or {}).get("cnt") or 0) > 0
        cursor.execute("""SELECT head_id FROM fee_obligations WHERE academic_year=%s AND head_id=%s
            UNION ALL SELECT head_id FROM fee_receipt_sources WHERE academic_year=%s AND head_id=%s LIMIT 1""",
            (academic_year,head_id,academic_year,head_id))
        has_references = bool(cursor.fetchone()) or has_payments or has_waivers

        previous = target.copy()
        target["is_active"] = False
        _save_fee_heads(cursor, academic_year, heads)

        if has_references:
            # Preserve fee_structure for historical reference; do not delete!
            _log_fee_audit(cursor, user or {}, "DEACTIVATE_FEE_HEAD", head_id, year=academic_year, previous=previous, updated=target)
            connection.commit()
            return {"message": "Fee head deactivated. Historical payment records and fee structure preserved."}
        else:
            cursor.execute("DELETE FROM fee_structure WHERE fee_type = %s AND academic_year = %s",
                           (target["name"], academic_year))
            _log_fee_audit(cursor, user or {}, "DELETE_FEE_HEAD", head_id, year=academic_year, previous=previous, updated=target)
            connection.commit()
            return {"message": "Fee head deleted."}


@router.get("/fees/structures")
def list_fee_structures(academic_year: str | None = None):
    try:
        with db_cursor(dictionary=True) as (cursor, _):
            academic_year = checked_year(cursor, academic_year)
            heads = _get_fee_heads(cursor, academic_year)
            head_by_name = {head.get("name", "").lower(): head for head in heads if head.get("is_active", True) and head.get("system_code") != "ADVANCE_PAYMENT"}
            cursor.execute(
                """SELECT fee_id, class_name, fee_type, amount FROM fee_structure
                   WHERE academic_year = %s ORDER BY fee_id DESC""",
                (academic_year,),
            )
            structures, seen = [], set()
            for row in cursor.fetchall():
                head = head_by_name.get(str(row["fee_type"] or "").lower())
                if not head:
                    continue
                structure_key = (_clean_class(row["class_name"]).upper(), int(head["head_id"]))
                if structure_key in seen:
                    continue
                seen.add(structure_key)
                structures.append({"class_name": structure_key[0], "fee_type": row["fee_type"],
                                   "head_id": head["head_id"], "amount": float(row["amount"] or 0)})
            return structures
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to load fee structures")
        raise HTTPException(status_code=500, detail="Unable to load fee structure.")


@router.put("/fees/structures/bulk")
def save_fee_structures(data: FeeStructureBulk, request: Request):
    FeeOverviewQuery(academic_year=data.academic_year)
    with db_cursor(dictionary=True, autocommit=False) as (cursor, connection):
        checked_year(cursor, data.academic_year, request=request, writing=True)
        heads = {
            int(head.get("head_id", 0)): head
            for head in _get_fee_heads(cursor, data.academic_year)
            if head.get("is_active", True)
            and head.get("system_code") != "ADVANCE_PAYMENT"
        }
        for item in data.items:
            head = heads.get(item.head_id)
            if not head:
                raise HTTPException(
                    status_code=404, detail=f"Fee head {item.head_id} not found."
                )
            class_name = _clean_class(item.class_name)
            cursor.execute(
                """SELECT amount FROM fee_structure WHERE academic_year=%s AND fee_type=%s
                AND UPPER(TRIM(REPLACE(class_name,'Class ','')))=UPPER(%s) ORDER BY fee_id DESC LIMIT 1 FOR UPDATE""",
                (data.academic_year, head["name"], class_name),
            )
            old = cursor.fetchone()
            if old and old["amount"] != item.amount:
                cursor.execute(
                    "SELECT student_id FROM student_personal_details WHERE UPPER(TRIM(REPLACE(`class`,'Class ','')))=UPPER(%s) ORDER BY student_id",
                    (class_name,),
                )
                for student in cursor.fetchall():
                    ledger.lock_student(cursor, student["student_id"])
                    state = _ledger(cursor, student["student_id"], data.academic_year)
                    if state["review_required"]:
                        raise HTTPException(
                            409,
                            "Review historic positions before changing this class fee.",
                        )
                    for obligation in state["rows"]:
                        if (
                            obligation["head_id"] == head["head_id"]
                            and obligation["effective_date"] <= _today()
                        ):
                            ledger.snapshot(cursor, state, obligation)
            # Older rows may have been stored as "Class 1" while the grid
            # stores "1". Remove either representation before saving so a
            # class/head has exactly one current amount.
            cursor.execute(
                """DELETE FROM fee_structure
                   WHERE UPPER(TRIM(REPLACE(class_name, 'Class ', ''))) = UPPER(%s)
                     AND fee_type = %s AND academic_year = %s""",
                (class_name, head["name"], data.academic_year),
            )
            if item.amount is not None:
                cursor.execute(
                    "INSERT INTO fee_structure(class_name, fee_type, amount, academic_year) VALUES (%s, %s, %s, %s)",
                    (
                        class_name,
                        head["name"],
                        Decimal(str(item.amount)),
                        data.academic_year,
                    ),
                )
            if (old or {}).get("amount") != item.amount:
                _log_fee_audit(cursor, request.state.user, "UPDATE_FEE_STRUCTURE", item.head_id,
                               year=data.academic_year, previous={"class":class_name,"amount":(old or {}).get("amount")},
                               updated={"class":class_name,"amount":item.amount})
        connection.commit()
    return {"message": "Fee structure saved.", "updated": len(data.items)}


def _ledger(cur, sid, year):
    class_key = _clean_class(_student_class(cur, sid, False)).upper()
    items = _class_fee_items(cur, year, class_key)
    waivers = _load_waivers(cur, year, [sid]).get(sid, {"all": False, "months": set()})
    return ledger.position(cur, sid, year, class_key, items, waivers, _today())


def _school(cur, year, class_key=None):
    params = ()
    class_clause = ""
    if class_key:
        normalized_class = _clean_class(class_key).upper()
        class_clause = " WHERE UPPER(TRIM(REPLACE(p.`class`,'Class ','')))= %s"
        params = (normalized_class,)
    cur.execute(
        """SELECT s.student_id,s.full_name,p.admission_no,p.section,p.`class` AS class_name
        FROM student_details s LEFT JOIN student_personal_details p USING(student_id)"""
        + class_clause
        + " ORDER BY s.student_id",
        params,
    )
    students = cur.fetchall()
    student_ids = [student["student_id"] for student in students]
    if not student_ids:
        return []
    grouped = ledger.ledger_rows(cur, year, student_ids=student_ids)
    waivers = _load_waivers(cur, year, student_ids)
    items_by_class = {}
    result = []
    for student in students:
        key = _clean_class(student["class_name"] or "").upper()
        if key not in items_by_class:
            items_by_class[key] = _class_fee_items(cur, year, key)
        sid = student["student_id"]
        state = ledger.position(
            cur,
            sid,
            year,
            key,
            items_by_class[key],
            waivers.get(sid, {"all": False, "months": set()}),
            _today(),
            grouped[sid],
        )
        result.append(dict(student, **state))
    return result


def _totals(states):
    return {
        k: sum((s["summary"][k] for s in states), 0)
        for k in (
            "total_fee",
            "due_to_date",
            "received_amount",
            "paid_amount",
            "advance_balance",
            "pending_amount",
            "outstanding",
            "overdue_amount",
            "transactions",
        )
    }


@router.get("/fees/overview")
def get_fee_overview(
    academic_year: str | None = None,
):
    with db_cursor(dictionary=True) as (cur, _):
        academic_year = checked_year(cur, academic_year)
        return fee_overview_from_cursor(cur, academic_year)


def fee_overview_from_cursor(cur, academic_year):
    """Calculate the existing overview using the caller's read transaction."""
    states = _school(cur, _valid_year(academic_year))
    t = _totals(states)
    months = {_month_start(int(academic_year[:4]), i): Decimal(0) for i in range(12)}
    statuses = {"Paid": 0, "Partial": 0, "Pending": 0}
    for state in states:
        for p in state["payments"]:
            statuses[p["status"]] += 1
            if p["status"] != "Pending":
                month = p["payment_date"].replace(day=1)
                months[month] = months.get(month, Decimal(0)) + p["amount_paid"]
    return dict(
        academic_year=academic_year,
        summary=dict(t, collected=t["received_amount"], billed=t["total_fee"]),
        monthly_collections=[
            dict(label=month.strftime("%b %Y"), amount=months[month]) for month in sorted(months)
        ],
        payment_statuses=statuses,
        review_required=any(s["review_required"] for s in states),
    )


@router.get("/fees/payment-records")
def get_class_payment_records(
    academic_year: str | None = None,
):
    with db_cursor(dictionary=True) as (cur, _):
        academic_year = checked_year(cur, academic_year)
        states = _school(cur, _valid_year(academic_year))
        cur.execute("SELECT name,display_name FROM classes ORDER BY sort_order,id")
        classes = []
        for c in cur.fetchall():
            group = [s for s in states if s["class_key"] == c["name"].upper()]
            t = _totals(group)
            classes.append(
                dict(
                    t,
                    class_key=c["name"],
                    class_name=c["display_name"],
                    total_students=len(group),
                    remaining_amount=t["pending_amount"],
                )
            )
    t = _totals(states)
    return dict(
        academic_year=academic_year,
        classes=classes,
        summary=dict(t, collected=t["received_amount"], revenue=t["total_fee"]),
    )


@router.get("/fees/class-students")
@router.get("/fees/all-students")
def get_class_student_fees(
    academic_year: str | None = None,
    class_key: str | None = None,
):
    with db_cursor(dictionary=True) as (cur, _):
        academic_year = checked_year(cur, academic_year)
        states = _school(cur, _valid_year(academic_year), class_key)
    return dict(
        academic_year=academic_year,
        students=[
            dict(s["summary"], student_id=s["student_id"], class_key=s["class_key"])
            for s in states
        ],
    )


@router.get("/fees/student-payments")
def get_student_payment_history(
    student_id: int = Query(gt=0),
    academic_year: str | None = None,
    request: Request = None,
):
    with db_cursor(dictionary=True) as (cur, _):
        academic_year = checked_year(cur, academic_year)
        state = _ledger(cur, student_id, _valid_year(academic_year))
        events={}
        if state["payments"]:
            ids=[p["payment_id"] for p in state["payments"]]
            cur.execute("SELECT action,event_utc,payment_id,entity_id,previous_values,updated_values FROM fee_audit_logs WHERE payment_id IN ("+
                        ",".join(["%s"]*len(ids))+") ORDER BY audit_id",tuple(ids))
            for event in cur.fetchall():
                utc,ist=clocks(event["event_utc"])
                record={"action":event["action"],"utc":utc,"ist":ist,"entity_id":event["entity_id"]}
                if request and request.state.user["role"]=="admin":
                    for key in ("previous_values","updated_values"):
                        raw=event[key]
                        record[key]=json.loads(raw) if isinstance(raw,str) else raw
                events.setdefault(event["payment_id"],[]).append(record)
        allocation_times={e["entity_id"]:e["ist"] for group in events.values() for e in group
                          if e["action"] in {"OPENING_ALLOCATION","ALLOCATE_PAYMENT","ADJUST_ADVANCE","SETTLE_ADVANCE"}}
        for allocation in state["allocations"]:
            allocation["audit_time_ist"]=allocation_times.get(allocation["allocation_id"])
        for p in state["payments"]:
            p.update(
                month=(
                    _period_label(p["fee_period"])
                    if p["fee_period"]
                    else "Unclassified"
                ),
                is_reversed=p["status"] == "Pending",
                audit_history=events.get(p["payment_id"],[]),
            )
        return dict(
            state,
            schedule=[
                o for o in state["rows"] if not o["period_key"].startswith("ALL")
            ],
            other_fees=[o for o in state["rows"] if o["period_key"].startswith("ALL")],
            no_class=not state["class_key"],
            fine_policy=dict(
                enabled=any(o["late_fee"] for o in state["rows"]),
                exempt_all=_load_waivers(cur, academic_year, [student_id])
                .get(student_id, {})
                .get("all", False),
            ),
        )


@router.get("/fees/advances")
def list_advances(academic_year: str | None = None):
    with db_cursor(dictionary=True) as (cur, _):
        academic_year = checked_year(cur, academic_year)
        states = _school(cur, _valid_year(academic_year))
    rows = []
    for s in states:
        for hid in {p["head_id"] for p in s["receipts"]}:
            receipts = [p for p in s["receipts"] if p["head_id"] == hid]
            available = sum(s["balances"][p["payment_id"]] for p in receipts)
            ids = {p["payment_id"] for p in receipts}
            utilized = sum(
                (
                    a["amount"]
                    for a in s["allocations"]
                    if a["payment_id"] in ids and a["kind"] in ("advance", "adjustment")
                ),
                Decimal(0),
            )
            if utilized or available:
                rows.append(
                    dict(
                        student_id=s["student_id"],
                        student=s["full_name"],
                        admission_no=s["admission_no"],
                        section=s["section"],
                        class_key=s["class_key"],
                        head_id=hid,
                        head=next((o["fee_type"] for o in s["rows"] if o["head_id"]==hid),receipts[-1]["fee_type"]),
                        received=available + utilized,
                        utilized=utilized,
                        available=available,
                        last_payment=receipts[-1]["payment_date"],
                    )
                )
    return dict(
        academic_year=academic_year,
        rows=rows,
        summary=dict(
            received=sum(r["received"] for r in rows),
            utilized=sum(r["utilized"] for r in rows),
            available=sum(r["available"] for r in rows),
            students=len({r["student_id"] for r in rows if r["available"]}),
        ),
    )


@router.post("/fees/advance-adjustments/preview")
def preview_adjustment(data: AdvanceAdjustment, request: Request):
    if request.state.user["role"] != "admin":
        raise HTTPException(403, "Administrator required.")
    with db_cursor(dictionary=True) as (cur, _):
        checked_year(cur, data.academic_year, request=request, writing=True)
        state = _ledger(cur, data.student_id, _valid_year(data.academic_year))
        credit = sum(
            state["balances"][p["payment_id"]]
            for p in state["receipts"]
            if p["head_id"] == data.source_head
        )
        due = sum(
            o["remaining_balance"]
            for o in state["rows"]
            if o["head_id"] == data.destination_head and o["effective_date"] <= _today()
        )
        source_due = sum(
            o["remaining_balance"]
            for o in state["rows"]
            if o["head_id"] == data.source_head and o["effective_date"] <= _today()
        )
        destination_credit = sum(
            state["balances"][p["payment_id"]]
            for p in state["receipts"]
            if p["head_id"] == data.destination_head
        )
        credit = max(Decimal(0), credit - source_due)
        due = max(Decimal(0), due - destination_credit)
        if (
            state["review_required"]
            or data.source_head == data.destination_head
            or data.amount > min(credit, due)
        ):
            raise HTTPException(
                409,
                "Source credit or destination outstanding is insufficient or requires review.",
            )
        return dict(
            before_credit=credit,
            session_revision=request.headers["X-Academic-Session-Revision"],
            after_credit=credit - data.amount,
            before_due=due,
            after_due=due - data.amount,
        )


@router.post("/fees/advance-adjustments")
def adjust_advance(data: AdvanceAdjustment, request: Request):
    if request.state.user["role"] != "admin":
        raise HTTPException(403, "Administrator required.")
    if data.source_head == data.destination_head:
        raise HTTPException(422, "Choose a different destination.")
    with db_cursor(dictionary=True) as (cur, _):
        checked_year(cur, data.academic_year, request=request, writing=True)
        if data.preview_revision != request.headers["X-Academic-Session-Revision"]:
            raise HTTPException(409, {"code": "academic_session_conflict"})
        ledger.lock_student(cur, data.student_id)
        state = _ledger(cur, data.student_id, _valid_year(data.academic_year))
        existing = [
            a
            for a in state["allocations"]
            if a["kind"] == "adjustment"
            and a["request_key"] == "adj:" + data.request_key
        ]
        if existing:
            sources = {p["payment_id"]: p["head_id"] for p in state["receipts"]}
            if (
                any(
                    a["destination_head"] != data.destination_head
                    or sources.get(a["payment_id"]) != data.source_head
                    or a["reason"] != data.reason
                    for a in existing
                )
                or sum(a["amount"] for a in existing) != data.amount
            ):
                raise HTTPException(409, "Adjustment key already used.")
            return {"message": "Adjustment already recorded."}
        ledger.allocate(cur, state, _today(), request.state.user)
        ledger.allocate(
            cur,
            state,
            _today(),
            request.state.user,
            source=data.source_head,
            destination=data.destination_head,
            limit=data.amount,
            reason=data.reason,
            key=data.request_key,
        )
    return {"message": "Advance adjusted."}


@router.post("/fees/reconcile")
def reconcile(request: Request = None):
    with db_cursor(dictionary=True) as (cur, _):
        cur.execute(
            "SELECT DISTINCT student_id,academic_year FROM fee_receipt_sources ORDER BY student_id,academic_year"
        )
        pairs = cur.fetchall()
    held = []
    for row in pairs:
        with db_cursor(dictionary=True) as (cur, _):
            ledger.lock_student(cur, row["student_id"])
            state = _ledger(cur, row["student_id"], row["academic_year"])
            if state["review_required"]:
                held.append(row)
            else:
                ledger.allocate(cur, state, _today(), request.state.user if request else {"username":"reconciliation","role":"system"})
    return {"processed": len(pairs) - len(held), "held": held}


# ---------------------------------------------------------------------------
# Per-student fee views (Fees > Students, class student lists, student profile)
#
# Admin-entered payments are stored in ``fee_payments`` with a ``fee_period``:
#   "YYYY-MM"          one installment of a Monthly fee head
#   "ALL:<year range>"  the whole year's amount of any other fee head
# Only rows with a fee_period, status Paid/Partial, count as money received.
#
# Late fine: a Monthly fee head can carry a ``late_fee``. A month is late when it is not paid
# in full on or before its due date. The fine is added to that month's amount due unless it is
# waived for the month, or for the student for the whole year (table ``fee_fine_waivers``).
# ---------------------------------------------------------------------------
_FEE_PERIOD_READY = False
_WAIVER_TABLE_READY = False


def _ensure_fee_period_column(cursor) -> None:
    """Check that the installed schema supports payment periods."""
    global _FEE_PERIOD_READY
    if _FEE_PERIOD_READY:
        return
    cursor.execute(
        """SELECT COUNT(*) AS n FROM information_schema.COLUMNS
           WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'fee_payments' AND COLUMN_NAME = 'fee_period'"""
    )
    if not int((cursor.fetchone() or {}).get("n") or 0):
        raise HTTPException(503, "Fee period schema is unavailable. Contact the administrator.")
    _FEE_PERIOD_READY = True


def _ensure_waiver_table(cursor) -> None:
    """Check that the installed schema supports fine waivers."""
    global _WAIVER_TABLE_READY
    if _WAIVER_TABLE_READY:
        return
    cursor.execute(
        """SELECT COUNT(*) AS n FROM information_schema.TABLES
           WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'fee_fine_waivers'"""
    )
    if not int((cursor.fetchone() or {}).get("n") or 0):
        raise HTTPException(503, "Fee waiver schema is unavailable. Contact the administrator.")
    _WAIVER_TABLE_READY = True


def _month_start(start_year: int, index: int) -> date:
    """First day of the index-th month of the academic year (0 = April)."""
    return date(start_year if index < 9 else start_year + 1, (index + 3) % 12 + 1, 1)


def _period_keys(start_year: int, academic_year: str) -> list[str]:
    """Every fee_period value that belongs to one academic year."""
    return [_month_start(start_year, index).strftime("%Y-%m") for index in range(12)] + [f"ALL:{academic_year}"]


def _period_label(period_key: str) -> str:
    if period_key.startswith("ALL"):
        return "Full year"
    try:
        return date.fromisoformat(f"{period_key}-01").strftime("%b %Y")
    except ValueError:
        return "Unclassified"


def _class_fee_items(cursor, academic_year: str, class_key: str) -> list[dict]:
    """Fees currently charged to one class, in fee-head order.

    Same rules as the Payment Records tab: only active fee heads count, and a
    blank or 0 amount in Fee Structure means "not charged".
    """
    heads = [head for head in _get_fee_heads(cursor, academic_year) if head.get("is_active", True) and head.get("system_code") != "ADVANCE_PAYMENT"]
    active_heads = {str(head.get("name", "")).strip().lower(): head for head in heads}
    order = {int(head.get("head_id", 0)): position for position, head in enumerate(heads)}
    cursor.execute(
        """SELECT fee_id, fee_type, amount FROM fee_structure
           WHERE academic_year = %s
             AND UPPER(TRIM(REPLACE(class_name, 'Class ', ''))) = %s
           ORDER BY fee_id DESC""",
        (academic_year, class_key),
    )
    items, seen = [], set()
    for row in cursor.fetchall():
        head = active_heads.get(str(row["fee_type"] or "").strip().lower())
        if not head:
            continue
        head_id = int(head.get("head_id", 0))
        if head_id in seen:
            continue
        seen.add(head_id)
        amount = Decimal(str(row["amount"] or 0))
        if amount <= 0:
            continue
        items.append({"head_id": head_id, "name": str(head.get("name", "")).strip(),
                      "frequency": head.get("frequency", "yearly"),
                      "due_day": head.get("due_day"), "amount": amount,
                      "late_fee": Decimal(str(head.get("late_fee") or 0)) if head.get("frequency") == "monthly" else Decimal(0)})
    items.sort(key=lambda item: order.get(item["head_id"], 0))
    return items


def _load_waivers(cursor, academic_year: str, student_ids: list | None = None) -> dict:
    """Late-fine waivers per student: {student_id: {"all": bool, "months": {(fee head, period)}}}."""
    _ensure_waiver_table(cursor)
    sql = "SELECT student_id, fee_type, fee_period FROM fee_fine_waivers WHERE academic_year = %s"
    params = [academic_year]
    if student_ids is not None:
        sql += f" AND student_id IN ({','.join(['%s'] * len(student_ids))})"
        params += list(student_ids)
    cursor.execute(sql, tuple(params))
    waivers = {}
    for row in cursor.fetchall():
        entry = waivers.setdefault(row["student_id"], {"all": False, "months": set()})
        if row["fee_type"] == "*" and row["fee_period"] == "ALL":
            entry["all"] = True
        else:
            entry["months"].add((str(row["fee_type"]).strip().lower(), row["fee_period"]))
    return waivers


def _student_class(cursor, student_id: int, required: bool = True) -> str:
    """The student's class key. A student with no class (for example one whose personal details were
    never filled in) has no fees: with required=True that is an error, otherwise "" is returned."""
    cursor.execute(
        """SELECT sd.student_id, spd.`class` AS class_key
           FROM student_details sd
           LEFT JOIN student_personal_details spd ON spd.student_id = sd.student_id
           WHERE sd.student_id = %s""",
        (student_id,),
    )
    student = cursor.fetchone()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")
    class_key = str(student["class_key"] or "").strip().upper()
    if required and not class_key:
        raise HTTPException(status_code=400, detail="This student has no class assigned yet. Add the class in the student's profile first.")
    return class_key


def _set_waiver(cursor, student_id: int, academic_year: str, fee_type: str, period: str, waived: bool, actor, reason=None) -> None:
    """Add or remove one late-fine waiver row."""
    _ensure_waiver_table(cursor)
    args=(student_id,academic_year,fee_type,period)
    cursor.execute("SELECT reason FROM fee_fine_waivers WHERE student_id=%s AND academic_year=%s AND fee_type=%s AND fee_period=%s",args)
    previous=cursor.fetchone()
    if waived:
        cursor.execute(
            """INSERT INTO fee_fine_waivers (student_id, academic_year, fee_type, fee_period, reason)
               VALUES (%s, %s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE reason = COALESCE(VALUES(reason), reason)""",
            (student_id, academic_year, fee_type, period, reason),
        )
    else:
        cursor.execute(
            "DELETE FROM fee_fine_waivers WHERE student_id = %s AND academic_year = %s AND fee_type = %s AND fee_period = %s",
            (student_id, academic_year, fee_type, period),
        )


    _log_fee_audit(cursor,actor,"WAIVE_FINE" if waived else "UNWAIVE_FINE",student_id,
                   student_id=student_id,year=academic_year,previous={"waived":previous is not None,"reason":(previous or {}).get("reason")},
                   updated={"fee_type":fee_type,"period":period,"waived":waived},reason=reason)


def _collection_fingerprint(data: FeePaymentUpdate) -> str:
    payload = data.model_dump(exclude={"idempotency_key"})
    payload["fee_type"] = data.fee_type.casefold()
    payload["payment_mode"] = data.payment_mode or "Cash"
    if data.amount_paid is not None:
        payload["amount_paid"] = format(data.amount_paid, ".2f")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _collection_receipt(cur, key, fingerprint):
    cur.execute("""SELECT s.request_fingerprint,p.payment_id,p.student_id,p.amount_paid,
                          p.payment_date,p.payment_mode,p.fee_type,p.fee_period,p.status
                   FROM fee_receipt_sources s JOIN fee_payments p USING(payment_id)
                   WHERE s.request_key=%s""", (key,))
    receipt = cur.fetchone()
    if receipt is None:
        return None
    stored = receipt.pop("request_fingerprint")
    if stored is None:
        raise HTTPException(409, "Historical receipt exists for this key. Verify it in payment history.")
    if stored != fingerprint:
        raise HTTPException(409, "Collection key already used for a different payment.")
    return dict(receipt, message="Payment recorded.")


@router.put("/fees/student-payments")
def update_student_fee_payment(data: FeePaymentUpdate, request: Request = None):
    year = _valid_year(data.academic_year)
    actor = request.state.user if request else {}
    if actor.get("role") == "staff" and (
        data.status == "Pending" or data.waive_fine is not None
    ):
        raise HTTPException(403, "Administrator required.")
    if data.status == "Pending":
        raise HTTPException(409, "Reverse the individual receipt from payment history.")
    try:
        day = date.fromisoformat(data.payment_date) if data.payment_date else _today()
    except ValueError:
        raise HTTPException(422, "Invalid payment date.")
    if day > _today():
        raise HTTPException(422, "Future collection date is invalid.")
    def _collect_tx(cur, _conn):
        checked_year(cur, data.academic_year, request=request, writing=True)
        ledger.lock_student(cur, data.student_id)
        fingerprint = _collection_fingerprint(data)
        prior = _collection_receipt(cur, data.idempotency_key, fingerprint)
        if prior is not None:
            return prior
        state = _ledger(cur, data.student_id, year)
        if state["review_required"]:
            raise HTTPException(
                409, "Review historical fee positions before collecting."
            )
        period = "ALL:" + year if data.period == "ALL" else data.period
        target = next(
            (
                o
                for o in state["rows"]
                if o["period_key"] == period
                and o["fee_type"].casefold() == data.fee_type.casefold()
            ),
            None,
        )
        if target is None:
            raise HTTPException(400, "Invalid fee head or period.")
        if data.waive_fine is True and target["paid_amount"] > target["principal"]:
            raise HTTPException(409, "A collected fine needs individual review.")
        if data.waive_fine is not None:
            _set_waiver(
                cur, data.student_id, year, target["fee_type"], period, data.waive_fine, actor, data.remarks
            )
            state = _ledger(cur, data.student_id, year)
        ledger.allocate(cur, state, _today(), actor)
        current = _ledger(cur, data.student_id, year)
        target = next(
            o
            for o in current["rows"]
            if o["head_id"] == target["head_id"] and o["period_key"] == period
        )
        amount = (
            target["remaining_balance"] - target["advance_applied"]
            if data.status == "Paid"
            else data.amount_paid
        )
        if amount is None or amount <= 0:
            raise HTTPException(400, "Enter a positive amount.")
        cur.execute(
            "SELECT full_name FROM student_details WHERE student_id=%s",
            (data.student_id,),
        )
        payer = cur.fetchone()["full_name"]
        status = "Paid" if amount >= target["remaining_balance"] else "Partial"
        cur.execute(
            """INSERT INTO fee_payments(student_id,student_name,class_name,fee_type,fee_period,amount_paid,payment_date,payment_mode,status,remarks)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                data.student_id,
                payer,
                state["class_key"],
                target["fee_type"],
                period,
                amount,
                day,
                data.payment_mode or "Cash",
                status,
                data.remarks,
            ),
        )
        pid = cur.lastrowid
        try:
            cur.execute(
                """INSERT INTO fee_receipt_sources(payment_id,student_id,academic_year,head_id,request_key,request_fingerprint)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
                (pid, data.student_id, year, target["head_id"], data.idempotency_key, fingerprint),
            )
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise HTTPException(409, "Collection key already used for a different payment.") from exc
            raise
        receipt = _collection_receipt(cur, data.idempotency_key, fingerprint)
        _log_fee_audit(cur, actor, "RECORD_PAYMENT", pid, student_id=data.student_id,
                       payment_id=pid, year=year, updated={k:v for k,v in receipt.items() if k!="message"} | {"remarks":data.remarks,"student_name":payer,"class_name":state["class_key"],"head_id":target["head_id"]})
        ledger.allocate(cur, _ledger(cur, data.student_id, year), _today(), actor)
        return receipt

    try:
        return run_transactional_with_retry(
            _collect_tx, dictionary=True, max_attempts=3, cursor_cm=db_cursor
        )
    except TransientDatabaseError as exc:
        raise HTTPException(
            503,
            "Fee service is temporarily busy. Please verify payment history before retrying.",
        ) from exc



@router.post("/fees/student-payments/{payment_id}/reverse")
def reverse_student_fee_payment(payment_id: int, data: FeePaymentReversalIn, request: Request = None):
    """Admin reverses a specific payment transaction with an audit reason."""
    user = getattr(request.state, "user", None) if request and hasattr(request, "state") else None
    if not user or user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only administrators can reverse payment transactions.")
    actor = user.get("username") or "admin"

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cursor, connection):
            cursor.execute(
                "SELECT payment_id, student_id, student_name, class_name, fee_type, fee_period, amount_paid, payment_date, payment_mode, status, remarks FROM fee_payments WHERE payment_id = %s",
                (payment_id,),
            )
            payment = cursor.fetchone()
            if not payment:
                raise HTTPException(status_code=404, detail="Payment transaction not found.")
            ledger.lock_student(cursor,payment["student_id"])
            cursor.execute("SELECT status FROM fee_payments WHERE payment_id=%s FOR UPDATE",(payment_id,))
            if cursor.fetchone()["status"]=="Pending":raise HTTPException(409,"Receipt already reversed.")
            cursor.execute("SELECT allocation_id FROM fee_allocations WHERE payment_id=%s AND kind IN ('advance','adjustment','opening') LIMIT 1 FOR UPDATE",(payment_id,))
            if cursor.fetchone():raise HTTPException(409,"Utilized advance requires manual reversal review.")
            if payment["status"] == "Pending" and "[REVERSED" in (payment["remarks"] or ""):
                raise HTTPException(status_code=400, detail="This payment has already been reversed.")

            reason = data.reason.strip()
            reversal_stamp = f"[REVERSED by {actor} on {_today().isoformat()}: {reason}]"
            orig_remarks = payment.get("remarks") or ""
            new_remarks = f"{orig_remarks} | {reversal_stamp}" if orig_remarks else reversal_stamp

            cursor.execute(
                "UPDATE fee_payments SET status = 'Pending', remarks = %s WHERE payment_id = %s",
                (new_remarks[:255], payment_id),
            )
            cursor.execute("SELECT academic_year FROM fee_receipt_sources WHERE payment_id=%s",(payment_id,))
            source=cursor.fetchone() or {}
            updated=dict(payment,status="Pending",remarks=new_remarks[:255])
            _log_fee_audit(cursor,user,"REVERSE_TRANSACTION",payment_id,student_id=payment["student_id"],
                           payment_id=payment_id,year=source.get("academic_year"),previous=payment,updated=updated,reason=reason)
            connection.commit()
            return {"message": "Payment reversed successfully.", "payment_id": payment_id}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to reverse payment")
        raise HTTPException(status_code=500, detail="Unable to reverse payment.")


@router.get("/fees/audit-logs")
def get_fee_audit_logs(request: Request, before_id: int | None = Query(None, gt=0), limit:int=Query(100,ge=1,le=500)):
    """Admin retrieves the fee audit log history."""
    user = getattr(request.state, "user", None) if request and hasattr(request, "state") else None
    if not user or user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only administrators can view fee audit logs.")
    with db_cursor(dictionary=True) as (cursor, _):
        condition = " WHERE audit_id < %s" if before_id else ""
        cursor.execute("SELECT * FROM fee_audit_logs"+condition+" ORDER BY audit_id DESC LIMIT %s",
                       (before_id,limit) if before_id else (limit,))
        rows=cursor.fetchall()
        for row in rows:
            row["timestamp"],row["timestamp_ist"]=clocks(row.pop("event_utc"))
            row["actor"]=row["actor_name"]
            for field in ("previous_values","updated_values","legacy_record"):
                if isinstance(row[field],str):row[field]=json.loads(row[field])
            row["details"]=(row["legacy_record"] or {}).get("details") if isinstance(row["legacy_record"],dict) else row["updated_values"]
        return {"audit_logs":rows,"next_before_id":rows[-1]["audit_id"] if len(rows)==limit else None}


@router.put("/fees/student-fine-waiver")
def update_fine_waiver(data: FineWaiverUpdate, request: Request = None):
    """Waive late fines for a student: one month of a Monthly fee, or every month of the year ("*")."""
    user = getattr(request.state, "user", None) if request and hasattr(request, "state") else None
    if user and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only administrators can update fine waivers.")
    actor = user.get("username") or "admin" if user else "admin"

    academic_year = FeeOverviewQuery(academic_year=data.academic_year).academic_year
    start_year = int(academic_year[:4])
    whole_year = data.fee_type == "*"
    if whole_year != (data.period == "ALL"):
        raise HTTPException(status_code=400, detail='Use fee type "*" with period ALL for the whole year, or a fee head with a month.')
    if not whole_year and data.period not in _period_keys(start_year, academic_year):
        raise HTTPException(status_code=400, detail="That month is outside the selected academic year.")

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cursor, connection):
            checked_year(cursor, data.academic_year, request=request, writing=True)
            ledger.lock_student(cursor,data.student_id)
            class_key = _student_class(cursor, data.student_id)
            fee_type = "*"
            if not whole_year:
                items = _class_fee_items(cursor, academic_year, class_key)
                item = next((i for i in items if i["name"].lower() == data.fee_type.strip().lower() and i["frequency"] == "monthly"), None)
                if not item:
                    raise HTTPException(status_code=400, detail="Late fines only apply to a Monthly fee set for the student's class.")
                if not item.get("late_fee") or item["late_fee"] <= 0:
                    raise HTTPException(status_code=400, detail="This fee head does not have late fines configured.")
                fee_type = item["name"]

            if data.waived:
                state=_ledger(cursor,data.student_id,academic_year)
                affected=[o for o in state["rows"] if whole_year or (o["fee_type"]==fee_type and o["period_key"]==data.period)]
                if any(o["paid_amount"]>o["principal"] for o in affected):
                    raise HTTPException(409,"A collected fine needs individual review before waiver.")
                if not whole_year and not any(o["fine"] for o in affected):
                    raise HTTPException(400,"No late fine applies to this installment.")

            _set_waiver(cursor, data.student_id, academic_year, fee_type, data.period, data.waived, user or {}, (data.reason or "").strip() or None)
            connection.commit()
        return {
            "message": "Late fine waived." if data.waived else "Late fine will be charged.",
            "student_id": data.student_id,
            "fee_type": fee_type,
            "period": data.period,
            "waived": data.waived,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to update late fine waiver")
        raise HTTPException(status_code=500, detail="Unable to save the late fine setting.")
