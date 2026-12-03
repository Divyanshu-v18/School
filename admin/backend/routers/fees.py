"""Read-only data API for the first Fees overview tab."""

import json
import logging
from decimal import Decimal
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query, Request

from database import db_cursor
from models.fee import FeeHeadIn, FeeOverviewQuery, FeePaymentReversalIn, FeePaymentUpdate, FeeStructureBulk, FineWaiverUpdate

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Fees"])
FREQUENCIES = {"monthly", "quarterly", "half_yearly", "yearly", "one_time"}


def _today() -> date:
    """Today's date in India (the server itself may run in UTC)."""
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


def _default_academic_year() -> str:
    today = _today()
    start = today.year if today.month >= 4 else today.year - 1
    return f"{start}-{start + 1}"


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


def _migrate_legacy_fee_heads(cursor) -> None:
    """Fee heads used to be shared by all years. Give them to the current year, once."""
    cursor.execute("SELECT setting_value FROM school_settings WHERE setting_key = 'fee_heads'")
    legacy = cursor.fetchone()
    if not legacy:
        return
    target = _heads_key(_default_academic_year())
    cursor.execute("SELECT setting_key FROM school_settings WHERE setting_key = %s", (target,))
    if not cursor.fetchone():
        cursor.execute("INSERT INTO school_settings(setting_key, setting_value) VALUES (%s, %s)",
                       (target, legacy.get("setting_value") or "[]"))
    cursor.execute("DELETE FROM school_settings WHERE setting_key = 'fee_heads'")


def _get_fee_heads(cursor, academic_year: str) -> list[dict]:
    query = "SELECT setting_value FROM school_settings WHERE setting_key = %s"
    cursor.execute(query, (_heads_key(academic_year),))
    row = cursor.fetchone()
    if not row:
        _migrate_legacy_fee_heads(cursor)
        cursor.execute(query, (_heads_key(academic_year),))
        row = cursor.fetchone()
    if not row:
        return []  # a year with no saved heads starts blank
    try:
        heads = json.loads(row.get("setting_value") or "[]")
    except (TypeError, json.JSONDecodeError):
        return []
    return heads if isinstance(heads, list) else []


def _save_fee_heads(cursor, academic_year: str, heads: list[dict]) -> None:
    cursor.execute(
        """INSERT INTO school_settings(setting_key, setting_value) VALUES (%s, %s)
           ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)""",
        (_heads_key(academic_year), json.dumps(heads)),
    )


@router.get("/fees/heads")
def list_fee_heads(academic_year: str = Query(default_factory=_default_academic_year)):
    academic_year = _valid_year(academic_year)
    with db_cursor(dictionary=True) as (cursor, _):
        return [head for head in _get_fee_heads(cursor, academic_year) if head.get("is_active", True)]


@router.post("/fees/heads")
def create_fee_head(data: FeeHeadIn, academic_year: str = Query(default_factory=_default_academic_year)):
    academic_year = _valid_year(academic_year)
    with db_cursor(dictionary=True) as (cursor, _):
        heads = _get_fee_heads(cursor, academic_year)
        if any(head.get("is_active", True) and head.get("name", "").lower() == data.name.lower() for head in heads):
            raise HTTPException(status_code=400, detail="A fee head with this name already exists.")
        head_id = max((int(head.get("head_id", 0)) for head in heads), default=0) + 1
        heads.append({"head_id": head_id, "name": data.name, "frequency": data.frequency,
                      "due_day": data.due_day, "description": data.description, "is_active": True,
                      "late_fee": data.late_fee if data.frequency == "monthly" else None})
        _save_fee_heads(cursor, academic_year, heads)
        return {"head_id": head_id, "message": "Fee head created."}


@router.put("/fees/heads/{head_id}")
def update_fee_head(head_id: int, data: FeeHeadIn, academic_year: str = Query(default_factory=_default_academic_year)):
    academic_year = _valid_year(academic_year)
    with db_cursor(dictionary=True) as (cursor, _):
        heads = _get_fee_heads(cursor, academic_year)
        target = next((head for head in heads if int(head.get("head_id", 0)) == head_id and head.get("is_active", True)), None)
        if not target:
            raise HTTPException(status_code=404, detail="Fee head not found.")
        if any(int(head.get("head_id", 0)) != head_id and head.get("is_active", True) and head.get("name", "").lower() == data.name.lower() for head in heads):
            raise HTTPException(status_code=400, detail="A fee head with this name already exists.")
        old_name = target["name"]
        target.update({"name": data.name, "frequency": data.frequency, "due_day": data.due_day, "description": data.description,
                       "late_fee": data.late_fee if data.frequency == "monthly" else None})
        _save_fee_heads(cursor, academic_year, heads)
        if old_name != data.name:
            # Only this academic year's amounts and payments follow the rename.
            cursor.execute("UPDATE fee_structure SET fee_type = %s WHERE fee_type = %s AND academic_year = %s",
                           (data.name, old_name, academic_year))
            _ensure_fee_period_column(cursor)
            period_keys = _period_keys(int(academic_year[:4]), academic_year)
            marks = ",".join(["%s"] * len(period_keys))
            cursor.execute(f"UPDATE fee_payments SET fee_type = %s WHERE fee_type = %s AND fee_period IN ({marks})",
                           (data.name, old_name, *period_keys))
            _ensure_waiver_table(cursor)
            cursor.execute("UPDATE fee_fine_waivers SET fee_type = %s WHERE fee_type = %s AND academic_year = %s",
                           (data.name, old_name, academic_year))
        return {"message": "Fee head updated."}


@router.delete("/fees/heads/{head_id}")
def delete_fee_head(head_id: int, academic_year: str = Query(default_factory=_default_academic_year), request: Request = None):
    academic_year = _valid_year(academic_year)
    start_year = int(academic_year[:4])

    user = getattr(request.state, "user", None) if request and hasattr(request, "state") else None
    if user and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only administrators can delete or deactivate fee heads.")
    actor = user.get("username") or "admin" if user else "admin"

    with db_cursor(dictionary=True, autocommit=False) as (cursor, connection):
        heads = _get_fee_heads(cursor, academic_year)
        target = next((head for head in heads if int(head.get("head_id", 0)) == head_id and head.get("is_active", True)), None)
        if not target:
            raise HTTPException(status_code=404, detail="Fee head not found.")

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
        has_references = has_payments or has_waivers

        target["is_active"] = False
        _save_fee_heads(cursor, academic_year, heads)

        if has_references:
            # Preserve fee_structure for historical reference; do not delete!
            _log_fee_audit(cursor, actor, "DEACTIVATE_FEE_HEAD", head_id, {
                "academic_year": academic_year, "name": target["name"],
                "note": "Fee head deactivated with active or reversed historical payment/waiver references preserved in fee structure and receipts."
            })
            connection.commit()
            return {"message": "Fee head deactivated. Historical payment records and fee structure preserved."}
        else:
            cursor.execute("DELETE FROM fee_structure WHERE fee_type = %s AND academic_year = %s",
                           (target["name"], academic_year))
            _log_fee_audit(cursor, actor, "DELETE_FEE_HEAD", head_id, {
                "academic_year": academic_year, "name": target["name"],
                "note": "Fee head and unused fee structure deleted."
            })
            connection.commit()
            return {"message": "Fee head deleted."}


@router.get("/fees/structures")
def list_fee_structures(academic_year: str = Query(default_factory=_default_academic_year)):
    try:
        academic_year = _valid_year(academic_year)
        with db_cursor(dictionary=True) as (cursor, _):
            heads = _get_fee_heads(cursor, academic_year)
            head_by_name = {head.get("name", "").lower(): head for head in heads if head.get("is_active", True)}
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
def save_fee_structures(data: FeeStructureBulk):
    FeeOverviewQuery(academic_year=data.academic_year)
    with db_cursor(dictionary=True, autocommit=False) as (cursor, connection):
        heads = {int(head.get("head_id", 0)): head for head in _get_fee_heads(cursor, data.academic_year) if head.get("is_active", True)}
        for item in data.items:
            head = heads.get(item.head_id)
            if not head:
                raise HTTPException(status_code=404, detail=f"Fee head {item.head_id} not found.")
            class_name = _clean_class(item.class_name)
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
                cursor.execute("INSERT INTO fee_structure(class_name, fee_type, amount, academic_year) VALUES (%s, %s, %s, %s)",
                               (class_name, head["name"], Decimal(str(item.amount)), data.academic_year))
        connection.commit()
    return {"message": "Fee structure saved.", "updated": len(data.items)}


@router.get("/fees/overview")
def get_fee_overview(
    academic_year: str = Query(default_factory=_default_academic_year),
):
    """Return receipt totals and an April-to-March collection series."""
    try:
        academic_year = _valid_year(academic_year)
        start_year = int(academic_year[:4])
        period_keys = _period_keys(start_year, academic_year)
        period_marks = ",".join(["%s"] * len(period_keys))

        with db_cursor(dictionary=True) as (cursor, _):
            _ensure_fee_period_column(cursor)
            _ensure_waiver_table(cursor)

            cursor.execute(
                """SELECT student_id, UPPER(TRIM(REPLACE(`class`, 'Class ', ''))) AS class_key
                   FROM student_personal_details WHERE `class` IS NOT NULL"""
            )
            students = cursor.fetchall()
            items_by_class = {
                key: _class_fee_items(cursor, academic_year, key)
                for key in {row["class_key"] for row in students if row["class_key"]}
            }
            records = _load_period_records(cursor, academic_year)
            waivers = _load_waivers(cursor, academic_year)

            cursor.execute(
                f"""
                SELECT
                    COALESCE(SUM(amount_paid), 0) AS collected,
                    COUNT(*) AS transactions
                FROM fee_payments
                WHERE fee_period IN ({period_marks})
                  AND status IN ('Paid', 'Partial')
                  AND amount_paid > 0
                """,
                tuple(period_keys),
            )
            totals = cursor.fetchone() or {}

            cursor.execute(
                f"""
                SELECT MONTH(payment_date) AS month_number,
                       COALESCE(SUM(amount_paid), 0) AS amount
                FROM fee_payments
                WHERE fee_period IN ({period_marks})
                  AND status IN ('Paid', 'Partial')
                  AND amount_paid > 0
                GROUP BY MONTH(payment_date)
                """,
                tuple(period_keys),
            )
            payments_by_month = {
                row["month_number"]: float(row["amount"] or 0)
                for row in cursor.fetchall()
            }

            cursor.execute(
                f"""
                SELECT status, COUNT(*) AS count
                FROM fee_payments
                WHERE fee_period IN ({period_marks})
                GROUP BY status
                """,
                tuple(period_keys),
            )
            status_counts = {"Paid": 0, "Partial": 0, "Pending": 0}
            for row in cursor.fetchall():
                if row["status"] in status_counts:
                    status_counts[row["status"]] = int(row["count"] or 0)

        today = _today()
        total_outstanding = 0.0
        total_billed = 0.0
        for row in students:
            class_key = row["class_key"]
            if not class_key or class_key not in items_by_class:
                continue
            position = _student_position(
                items_by_class[class_key], academic_year, start_year,
                records.get(row["student_id"], {}), waivers.get(row["student_id"]), today
            )
            total_billed += position["total"]
            total_outstanding += position["pending"]

        total_billed = round(total_billed, 2)
        total_collected = round(float(totals.get("collected") or 0), 2)
        total_outstanding = round(total_outstanding, 2)

        months = [(4, "Apr"), (5, "May"), (6, "Jun"), (7, "Jul"), (8, "Aug"), (9, "Sep"),
                  (10, "Oct"), (11, "Nov"), (12, "Dec"), (1, "Jan"), (2, "Feb"), (3, "Mar")]
        return {
            "academic_year": academic_year,
            "summary": {
                "collected": total_collected,
                "outstanding": total_outstanding,
                "billed": total_billed,
                "transactions": int(totals.get("transactions") or 0),
            },
            "monthly_collections": [
                {"label": label, "amount": payments_by_month.get(month, 0.0)}
                for month, label in months
            ],
            "payment_statuses": status_counts,
        }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to load fee overview")
        raise HTTPException(status_code=500, detail="Unable to load fee overview.")


@router.get("/fees/payment-records")
def get_class_payment_records(
    academic_year: str = Query(default_factory=_default_academic_year),
):
    """Return class-level totals for the payment-records tab.

    Every student's fees are worked out one by one (including late fines), then added up per class.
    """
    try:
        academic_year = _valid_year(academic_year)
        start_year = int(academic_year[:4])
        with db_cursor(dictionary=True) as (cursor, _):
            cursor.execute("SELECT name, display_name FROM classes ORDER BY sort_order, id")
            classes = [(row["name"].upper(), row["display_name"]) for row in cursor.fetchall()]

        with db_cursor(dictionary=True) as (cursor, _):
            cursor.execute("""SELECT student_id, UPPER(TRIM(REPLACE(`class`, 'Class ', ''))) AS class_key
                              FROM student_personal_details""")
            students = cursor.fetchall()
            items_by_class = {key: _class_fee_items(cursor, academic_year, key)
                              for key in {row["class_key"] for row in students if row["class_key"]}}
            records = _load_period_records(cursor, academic_year)
            waivers = _load_waivers(cursor, academic_year)

        today = _today()
        totals = {}
        for row in students:
            entry = totals.setdefault(row["class_key"], {"students": 0, "total": 0.0, "received": 0.0,
                                                         "remaining": 0.0, "transactions": 0})
            entry["students"] += 1
            if not row["class_key"]:
                continue
            position = _student_position(items_by_class[row["class_key"]], academic_year, start_year,
                                         records.get(row["student_id"], {}), waivers.get(row["student_id"]), today)
            entry["total"] += position["total"]
            entry["received"] += position["paid"]
            entry["remaining"] += position["pending"]
            entry["transactions"] += position["transactions"]

        result = []
        for class_key, class_name in classes:
            entry = totals.get(class_key, {"students": 0, "total": 0.0, "received": 0.0, "remaining": 0.0, "transactions": 0})
            result.append({"class_key": class_key, "class_name": class_name, "total_students": entry["students"],
                           "total_fee": round(entry["total"], 2), "received_amount": round(entry["received"], 2),
                           "remaining_amount": round(entry["remaining"], 2), "transactions": entry["transactions"]})

        return {"academic_year": academic_year,
                "summary": {"revenue": round(sum(row["total_fee"] for row in result), 2),
                            "collected": round(sum(row["received_amount"] for row in result), 2),
                            "transactions": sum(row["transactions"] for row in result)},
                "classes": result}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to load class payment records")
        raise HTTPException(status_code=500, detail="Unable to load payment records.")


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
YEARLY_MULTIPLIERS = {"monthly": 12, "quarterly": 4, "half_yearly": 2, "yearly": 1, "one_time": 1}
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
    return date.fromisoformat(f"{period_key}-01").strftime("%b %Y")


def _class_fee_items(cursor, academic_year: str, class_key: str) -> list[dict]:
    """Fees currently charged to one class, in fee-head order.

    Same rules as the Payment Records tab: only active fee heads count, and a
    blank or 0 amount in Fee Structure means "not charged".
    """
    heads = [head for head in _get_fee_heads(cursor, academic_year) if head.get("is_active", True)]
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
        amount = float(row["amount"] or 0)
        if amount <= 0:
            continue
        items.append({"head_id": head_id, "name": str(head.get("name", "")).strip(),
                      "frequency": head.get("frequency", "yearly"),
                      "due_day": head.get("due_day"), "amount": amount,
                      "late_fee": float(head.get("late_fee") or 0) if head.get("frequency") == "monthly" else 0.0})
    items.sort(key=lambda item: order.get(item["head_id"], 0))
    return items


def _log_fee_audit(cursor, actor: str, action: str, entity_id: int, details: dict) -> None:
    """Store fee audit event in school_settings JSON log."""
    now_iso = datetime.now().isoformat()
    log_entry = {
        "timestamp": now_iso,
        "actor": actor,
        "action": action,
        "entity_id": entity_id,
        "details": details,
    }
    cursor.execute("SELECT setting_value FROM school_settings WHERE setting_key = 'fee_audit_logs'")
    row = cursor.fetchone()
    logs = []
    if row and row.get("setting_value"):
        try:
            logs = json.loads(row["setting_value"])
        except Exception:
            logs = []
    logs.append(log_entry)
    if len(logs) > 1000:
        logs = logs[-1000:]
    cursor.execute(
        """INSERT INTO school_settings (setting_key, setting_value) VALUES ('fee_audit_logs', %s)
           ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)""",
        (json.dumps(logs),),
    )


def _load_period_records(cursor, academic_year: str, student_ids: list | None = None) -> dict:
    """Money received per student: {student_id: {(fee head, fee_period): {...}}}."""
    _ensure_fee_period_column(cursor)
    period_keys = _period_keys(int(academic_year[:4]), academic_year)
    marks = ",".join(["%s"] * len(period_keys))
    sql = f"""SELECT payment_id, student_id, fee_type, fee_period, amount_paid, payment_date, payment_mode, remarks
              FROM fee_payments
              WHERE status IN ('Paid', 'Partial') AND fee_period IN ({marks})"""
    params = list(period_keys)
    if student_ids is not None:
        sql += f" AND student_id IN ({','.join(['%s'] * len(student_ids))})"
        params += list(student_ids)
    cursor.execute(sql + " ORDER BY payment_date, payment_id", tuple(params))
    records = {}
    for row in cursor.fetchall():
        sid = row["student_id"]
        key = (str(row["fee_type"] or "").strip().lower(), row["fee_period"])
        student_dict = records.setdefault(sid, {})
        amt = float(row["amount_paid"] or 0)
        if key not in student_dict:
            student_dict[key] = {
                "amount": amt,
                "payment_date": row["payment_date"],
                "payment_mode": row["payment_mode"],
                "remarks": row["remarks"],
                "transactions": [row],
            }
        else:
            student_dict[key]["amount"] = round(student_dict[key]["amount"] + amt, 2)
            student_dict[key]["payment_date"] = row["payment_date"]
            student_dict[key]["payment_mode"] = row["payment_mode"]
            student_dict[key]["transactions"].append(row)
            if row.get("remarks"):
                ex_rem = student_dict[key].get("remarks")
                student_dict[key]["remarks"] = f"{ex_rem} | {row['remarks']}" if ex_rem else row["remarks"]
    return records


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


def _status_for(paid: float, amount: float, due: date | None, today: date) -> str:
    if paid >= amount - 0.005:
        return "Paid"
    if paid > 0:
        return "Partial"
    if due and due < today:
        return "Overdue"
    return "Pending"


def _installment_due(item: dict, first: date) -> date | None:
    """Due date of a Monthly fee in the month starting at ``first`` (None if the head has no due day)."""
    return date(first.year, first.month, int(item["due_day"])) if item.get("due_day") else None


def _late_fine(late_fee: float, base: float, due: date | None, record: dict | None,
               waived: bool, today: date) -> tuple[float, bool]:
    """Return (fine to pay, month is late).

    A month is on time only if it was paid in full on or before its due date. Otherwise it is late
    once the due date has passed, or when a payment was made after the due date.
    """
    if not late_fee or not due:
        return 0.0, False
    on_time = False
    if record is not None:
        txs = record.get("transactions")
        if txs:
            paid_on_time = sum(float(tx.get("amount_paid") or 0) for tx in txs
                               if tx.get("payment_date") and tx["payment_date"] <= due)
            on_time = paid_on_time >= base - 0.005
        else:
            on_time = record["amount"] >= base - 0.005 and bool(record.get("payment_date") and record["payment_date"] <= due)
    late = (not on_time) and (today > due or bool(record is not None and record.get("payment_date") and record["payment_date"] > due))
    return (0.0 if waived else float(late_fee)) if late else 0.0, late


def _build_monthly_schedule(items: list[dict], start_year: int, records: dict, waivers: dict | None, today: date) -> list[dict]:
    """One row per month (April..March) for each Monthly fee head, including any late fine and advance credit."""
    waivers = waivers or {"all": False, "months": set()}
    rows = []
    carry_forwards = {}
    for index in range(12):
        first = _month_start(start_year, index)
        period_key = first.strftime("%Y-%m")
        for item in items:
            name = item["name"].lower()
            record = records.get((name, period_key))
            due = _installment_due(item, first)
            waived_month = (name, period_key) in waivers["months"]
            fine, late = _late_fine(item.get("late_fee"), item["amount"], due, record,
                                    waivers["all"] or waived_month, today)
            total_due = round(item["amount"] + fine, 2)
            direct_paid = round(record["amount"], 2) if record else 0.0

            prev_carry = carry_forwards.get(name, 0.0)
            available = round(direct_paid + prev_carry, 2)
            advance_applied = round(min(prev_carry, max(total_due - direct_paid, 0.0)), 2)

            if available > total_due:
                carry_forwards[name] = round(available - total_due, 2)
            else:
                carry_forwards[name] = 0.0

            discrepancy = round(max(direct_paid - total_due, 0.0), 2)
            remaining_balance = round(max(total_due - available, 0.0), 2)
            rows.append({"period": first.strftime("%b %Y"), "period_key": period_key,
                         "fee_type": item["name"], "amount": item["amount"],
                         "late_fee": float(item.get("late_fee") or 0), "fine": fine,
                         "fine_waived": bool(late and (waivers["all"] or waived_month)),
                         "waived_month": waived_month, "total_due": total_due, "paid_amount": direct_paid,
                         "advance_applied": advance_applied,
                         "remaining_balance": remaining_balance,
                         "status": _status_for(available, total_due, due, today),
                         "due_date": due.isoformat() if due else None,
                         "payment_date": record["payment_date"].isoformat() if record else None,
                         "payment_mode": record["payment_mode"] if record else None,
                         "remarks": record["remarks"] if record else None,
                         "discrepancy": discrepancy})
    return rows


def _build_other_fees(items: list[dict], academic_year: str, start_year: int, records: dict, today: date) -> list[dict]:
    """One row per non-monthly fee head, with the whole year's amount for that head."""
    rows = []
    for item in items:
        installments = YEARLY_MULTIPLIERS.get(item["frequency"], 1)
        total = round(item["amount"] * installments, 2)
        record = records.get((item["name"].lower(), f"ALL:{academic_year}"))
        paid = round(record["amount"], 2) if record else 0.0
        discrepancy = round(max(paid - total, 0.0), 2)
        remaining_balance = round(max(total - paid, 0.0), 2)
        first = _month_start(start_year, 0)
        due = date(first.year, first.month, int(item["due_day"])) if item.get("due_day") else None
        rows.append({"fee_type": item["name"], "frequency": item["frequency"], "period_key": "ALL",
                     "unit_amount": item["amount"], "installments": installments,
                     "total_amount": total, "total_due": total, "paid_amount": paid,
                     "advance_applied": 0.0,
                     "remaining_balance": remaining_balance,
                     "status": _status_for(paid, total, due, today),
                     "due_date": due.isoformat() if due else None,
                     "payment_date": record["payment_date"].isoformat() if record else None,
                     "payment_mode": record["payment_mode"] if record else None,
                     "remarks": record["remarks"] if record else None,
                     "discrepancy": discrepancy})
    return rows


def _student_position(items: list[dict], academic_year: str, start_year: int,
                      records: dict, waivers: dict | None, today: date) -> dict:
    """Everything owed and paid by one student for the academic year."""
    monthly = _build_monthly_schedule([i for i in items if i["frequency"] == "monthly"], start_year, records, waivers, today)
    other = _build_other_fees([i for i in items if i["frequency"] != "monthly"], academic_year, start_year, records, today)
    rows = monthly + other
    base = sum(row["amount"] for row in monthly) + sum(row["total_amount"] for row in other)
    fine = sum(row["fine"] for row in monthly)
    total = base + fine

    matched_keys = (
        {(row["fee_type"].lower(), row["period_key"]) for row in monthly}
        | {(row["fee_type"].lower(), f"ALL:{academic_year}") for row in other}
    )
    unmatched_paid = sum(round(rec["amount"], 2) for key, rec in records.items() if key not in matched_keys and rec.get("amount"))

    paid = sum(row["paid_amount"] for row in rows) + unmatched_paid
    overdue = sum(row["remaining_balance"] for row in rows
                  if row["due_date"] and date.fromisoformat(row["due_date"]) < today)
    discrepancy = sum(row.get("discrepancy", 0.0) for row in rows) + unmatched_paid
    transactions = sum(len(rec["transactions"]) for rec in records.values())

    return {"schedule": monthly, "other_fees": other, "base": round(base, 2), "fine": round(fine, 2),
            "total": round(total, 2), "paid": round(paid, 2), "pending": round(sum(row["remaining_balance"] for row in rows), 2),
            "overdue": round(overdue, 2), "transactions": transactions,
            "discrepancy": round(discrepancy, 2)}


def _student_rows(students: list, items_by_class: dict, academic_year: str, start_year: int,
                  records: dict, waivers: dict, today: date) -> list[dict]:
    result = []
    for row in students:
        class_key = str(row["class_key"]).strip().upper()
        position = _student_position(items_by_class[class_key], academic_year, start_year,
                                     records.get(row["student_id"], {}), waivers.get(row["student_id"]), today)
        result.append({"student_id": row["student_id"], "class_key": class_key,
                       "total_fee": position["total"], "late_fine": position["fine"],
                       "paid_amount": position["paid"], "pending_amount": position["pending"],
                       "overdue_amount": position["overdue"]})
    return result


@router.get("/fees/class-students")
def get_class_student_fees(
    class_key: str = Query(...),
    academic_year: str = Query(default_factory=_default_academic_year),
):
    """Total / paid / pending / overdue fee for every student of one class."""
    try:
        academic_year = _valid_year(academic_year)
        class_key = class_key.strip().upper()
        start_year = int(academic_year[:4])

        with db_cursor(dictionary=True) as (cursor, _):
            cursor.execute("SELECT 1 AS found FROM classes WHERE UPPER(name) = %s", (class_key,))
            if cursor.fetchone() is None:
                raise HTTPException(status_code=400, detail="Unknown class.")
            cursor.execute("SELECT student_id, `class` AS class_key FROM student_personal_details WHERE `class` = %s", (class_key,))
            students = cursor.fetchall()
            items_by_class = {class_key: _class_fee_items(cursor, academic_year, class_key)}
            records = _load_period_records(cursor, academic_year)
            waivers = _load_waivers(cursor, academic_year)

        return {"academic_year": academic_year, "class_key": class_key,
                "students": _student_rows(students, items_by_class, academic_year, start_year, records, waivers, _today())}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to load class student fees")
        raise HTTPException(status_code=500, detail="Unable to load student fees.")


@router.get("/fees/all-students")
def get_all_student_fees(academic_year: str = Query(default_factory=_default_academic_year)):
    """Total / paid / pending / overdue fee for every student (Fees > Students tab)."""
    try:
        academic_year = _valid_year(academic_year)
        start_year = int(academic_year[:4])

        with db_cursor(dictionary=True) as (cursor, _):
            cursor.execute("SELECT student_id, `class` AS class_key FROM student_personal_details WHERE `class` IS NOT NULL")
            students = cursor.fetchall()
            items_by_class = {key: _class_fee_items(cursor, academic_year, key)
                              for key in {str(row["class_key"]).strip().upper() for row in students}}
            records = _load_period_records(cursor, academic_year)
            waivers = _load_waivers(cursor, academic_year)

        return {"academic_year": academic_year,
                "students": _student_rows(students, items_by_class, academic_year, start_year, records, waivers, _today())}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to load all student fees")
        raise HTTPException(status_code=500, detail="Unable to load student fees.")


@router.get("/fees/student-payments")
def get_student_payment_history(
    student_id: int = Query(gt=0),
    academic_year: str = Query(default_factory=_default_academic_year),
):
    """Monthly fee schedule, other fees and receipt history of one student."""
    try:
        academic_year = _valid_year(academic_year)
        start_year = int(academic_year[:4])

        with db_cursor(dictionary=True) as (cursor, _):
            _ensure_fee_period_column(cursor)
            class_key = _student_class(cursor, student_id, required=False)
            if not class_key:
                # No class (incomplete student record): nothing is charged, and the page can say why.
                return {"academic_year": academic_year, "student_id": student_id, "class_key": "", "no_class": True,
                        "summary": {"total_fee": 0, "late_fine": 0, "paid_amount": 0, "pending_amount": 0},
                        "fine_policy": {"enabled": False, "exempt_all": False},
                        "schedule": [], "other_fees": [], "payments": []}
            items = _class_fee_items(cursor, academic_year, class_key)
            waivers = _load_waivers(cursor, academic_year, [student_id]).get(student_id, {"all": False, "months": set()})

            period_keys = _period_keys(start_year, academic_year)
            period_marks = ",".join(["%s"] * len(period_keys))
            cursor.execute(
                f"""SELECT payment_id, fee_type, fee_period, amount_paid, payment_date, payment_mode, status, remarks
                    FROM fee_payments
                    WHERE student_id = %s AND fee_period IN ({period_marks})
                    ORDER BY payment_date, payment_id""",
                (student_id, *period_keys),
            )
            payments, records = [], {}
            for row in cursor.fetchall():
                fee_type = str(row["fee_type"] or "").strip()
                amount = float(row["amount_paid"] or 0)
                is_rev = row["status"] == "Pending" and "[REVERSED" in (row.get("remarks") or "")
                if row["status"] in ("Paid", "Partial"):
                    key = (fee_type.lower(), row["fee_period"])
                    if key not in records:
                        records[key] = {
                            "amount": amount, "payment_date": row["payment_date"],
                            "payment_mode": row["payment_mode"], "remarks": row["remarks"],
                            "transactions": [row],
                        }
                    else:
                        records[key]["amount"] = round(records[key]["amount"] + amount, 2)
                        records[key]["payment_date"] = row["payment_date"]
                        records[key]["payment_mode"] = row["payment_mode"]
                        records[key]["transactions"].append(row)
                payments.append({
                    "payment_id": row["payment_id"],
                    "month": _period_label(row["fee_period"]),
                    "fee_period": row["fee_period"],
                    "fee_type": row["fee_type"],
                    "amount_paid": amount,
                    "payment_date": row["payment_date"].isoformat() if row.get("payment_date") else None,
                    "payment_mode": row["payment_mode"],
                    "status": "Reversed" if is_rev else row["status"],
                    "remarks": row["remarks"],
                    "is_reversed": is_rev,
                })

        position = _student_position(items, academic_year, start_year, records, waivers, _today())

        # Include historical fees that were paid but are no longer active in fee structure
        other_fees = list(position["other_fees"])
        matched_other = {row["fee_type"].lower() for row in other_fees}
        matched_monthly = {row["fee_type"].lower() for row in position["schedule"]}
        for (ftype, period), rec in records.items():
            if ftype not in matched_other and ftype not in matched_monthly:
                rec_amt = round(rec.get("amount", 0.0), 2)
                if rec_amt > 0:
                    txs = rec.get("transactions") or []
                    fee_label = (txs[0].get("fee_type") if txs else ftype).strip()
                    other_fees.append({
                        "fee_type": fee_label,
                        "frequency": "yearly",
                        "period_key": period,
                        "unit_amount": rec_amt,
                        "installments": 1,
                        "total_amount": rec_amt,
                        "total_due": rec_amt,
                        "paid_amount": rec_amt,
                        "advance_applied": 0.0,
                        "remaining_balance": 0.0,
                        "status": "Paid",
                        "due_date": None,
                        "payment_date": rec["payment_date"].isoformat() if rec.get("payment_date") else None,
                        "payment_mode": rec.get("payment_mode"),
                        "remarks": rec.get("remarks"),
                        "discrepancy": 0.0,
                        "is_historical": True,
                    })
                    matched_other.add(ftype)

        return {"academic_year": academic_year, "student_id": student_id, "class_key": class_key,
                "summary": {"total_fee": position["total"], "late_fine": position["fine"],
                            "paid_amount": position["paid"], "pending_amount": position["pending"]},
                "fine_policy": {"enabled": any(item["late_fee"] > 0 for item in items if item["frequency"] == "monthly"),
                                "exempt_all": waivers["all"]},
                "schedule": position["schedule"], "other_fees": other_fees, "payments": payments}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to load student payment history")
        raise HTTPException(status_code=500, detail="Unable to load payment history.")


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


def _set_waiver(cursor, student_id: int, academic_year: str, fee_type: str, period: str, waived: bool, reason=None) -> None:
    """Add or remove one late-fine waiver row."""
    _ensure_waiver_table(cursor)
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


@router.put("/fees/student-payments")
def update_student_fee_payment(data: FeePaymentUpdate, request: Request = None):
    """Admin records a fee payment transaction (full or partial) or reverses an installment."""
    user = getattr(request.state, "user", {}) if request else {}
    if user.get("role") == "staff" and (data.status == "Pending" or data.waive_fine is not None):
        raise HTTPException(403, "Only administrators can reverse payments or change fine waivers.")
    academic_year = _valid_year(data.academic_year)
    start_year = int(academic_year[:4])
    period_key = f"ALL:{academic_year}" if data.period == "ALL" else data.period
    if period_key not in _period_keys(start_year, academic_year):
        raise HTTPException(status_code=400, detail="That month is outside the selected academic year.")
    try:
        payment_date = date.fromisoformat(data.payment_date) if data.payment_date else _today()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid payment date.")

    user = getattr(request.state, "user", None) if request and hasattr(request, "state") else None
    actor = user.get("username") or "admin" if user else "admin"

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cursor, connection):
            cursor.execute("SELECT student_id FROM student_details WHERE student_id = %s FOR UPDATE", (data.student_id,))
            if not cursor.fetchone():
                raise HTTPException(404, "Student not found.")
            _ensure_fee_period_column(cursor)
            class_key = _student_class(cursor, data.student_id)

            items = _class_fee_items(cursor, academic_year, class_key)
            item = next((i for i in items if i["name"].lower() == data.fee_type.strip().lower()), None)
            if not item:
                raise HTTPException(status_code=400, detail="This fee is not set in Fee Structure for the student's class.")
            is_monthly = item["frequency"] == "monthly"
            if is_monthly == (data.period == "ALL"):
                raise HTTPException(status_code=400, detail="The period does not match this fee's frequency.")

            # Duplicate prevention 1: Idempotency key
            if data.idempotency_key and data.status != "Pending":
                clean_idemp = data.idempotency_key.strip()
                cursor.execute(
                    """SELECT payment_id, amount_paid, payment_date, status, remarks FROM fee_payments
                       WHERE student_id = %s AND fee_type = %s AND fee_period = %s
                         AND LOCATE(%s, remarks) > 0 LIMIT 1""",
                    (data.student_id, item["name"], period_key, f"[idemp:{clean_idemp}]"),
                )
                idemp_match = cursor.fetchone()
                if idemp_match:
                    connection.commit()
                    return {
                        "message": "Payment already recorded (idempotent request).",
                        "payment_id": idemp_match["payment_id"],
                        "amount_paid": float(idemp_match["amount_paid"]),
                        "status": idemp_match["status"],
                    }

            # Query existing active payments for this student and installment
            cursor.execute(
                """SELECT payment_id, amount_paid, payment_date, payment_mode, status, remarks, created_at
                   FROM fee_payments
                   WHERE student_id = %s AND fee_type = %s AND fee_period = %s AND status IN ('Paid', 'Partial')
                   ORDER BY payment_id""",
                (data.student_id, item["name"], period_key),
            )
            existing_active = cursor.fetchall()
            previously_paid = round(sum(float(r["amount_paid"] or 0) for r in existing_active), 2)

            # late fine: waiver choice first, because it changes the amount due
            if is_monthly and data.waive_fine is not None:
                _set_waiver(cursor, data.student_id, academic_year, item["name"], period_key, bool(data.waive_fine))
                _log_fee_audit(cursor, actor, "WAIVE_FINE" if data.waive_fine else "UNWAIVE_FINE", data.student_id, {
                    "fee_type": item["name"], "period": period_key, "waived": data.waive_fine, "reason": data.remarks
                })
            waivers = _load_waivers(cursor, academic_year, [data.student_id]).get(data.student_id, {"all": False, "months": set()})
            waived = waivers["all"] or (item["name"].lower(), period_key) in waivers["months"]

            if is_monthly:
                fine = 0.0
                due_date = _installment_due(item, date.fromisoformat(f"{period_key}-01"))
                paid_on_time = sum(float(r["amount_paid"] or 0) for r in existing_active
                                   if r.get("payment_date") and due_date and r["payment_date"] <= due_date)
                on_time = paid_on_time >= item["amount"] - 0.005
                if data.status != "Pending" and item.get("late_fee") and not waived and not on_time:
                    if (due_date and payment_date > due_date) or (due_date and _today() > due_date):
                        fine = float(item["late_fee"])
                due = round(item["amount"] + fine, 2)
            else:
                due = round(item["amount"] * YEARLY_MULTIPLIERS.get(item["frequency"], 1), 2)

            advance_applied = 0.0
            if is_monthly:
                records = _load_period_records(cursor, academic_year, [data.student_id])
                schedule = _build_monthly_schedule([item], start_year, records.get(data.student_id, {}), waivers, _today())
                month = next(row for row in schedule if row["period_key"] == period_key)
                advance_applied = month["advance_applied"]
            remaining_due = round(max(due - previously_paid - advance_applied, 0.0), 2)

            # Case A: Status == Pending -> Safe reversal (do not hard-delete audit history!)
            if data.status == "Pending":
                reversal_reason = data.remarks.strip() if data.remarks else "Reverted to pending by administrator"
                reversal_stamp = f"[REVERSED by {actor} on {_today().isoformat()}: {reversal_reason}]"
                for r in existing_active:
                    orig_rem = r.get("remarks") or ""
                    new_rem = f"{orig_rem} | {reversal_stamp}" if orig_rem else reversal_stamp
                    cursor.execute(
                        "UPDATE fee_payments SET status = 'Pending', remarks = %s WHERE payment_id = %s",
                        (new_rem[:255], r["payment_id"]),
                    )
                    _log_fee_audit(cursor, actor, "REVERT_TO_PENDING", r["payment_id"], {
                        "student_id": data.student_id, "fee_type": item["name"], "fee_period": period_key,
                        "amount_reversed": float(r["amount_paid"]), "reason": reversal_reason,
                    })
                connection.commit()
                return {"message": "Installment marked as pending. Existing transactions preserved as reversed."}

            # Determine payment amount
            if data.status == "Paid":
                if remaining_due <= 0:
                    raise HTTPException(status_code=400, detail="This fee installment has already been paid in full.")
                amount = remaining_due
            else:
                if data.amount_paid is None or data.amount_paid <= 0:
                    raise HTTPException(status_code=400, detail="Enter an amount greater than 0.")
                amount = round(data.amount_paid, 2)

            # Duplicate prevention 2: Rapid concurrent resubmission check (4-second window)
            cursor.execute(
                """SELECT payment_id FROM fee_payments
                   WHERE student_id = %s AND fee_type = %s AND fee_period = %s
                     AND amount_paid = %s AND status IN ('Paid', 'Partial')
                     AND created_at >= NOW() - INTERVAL 4 SECOND""",
                (data.student_id, item["name"], period_key, Decimal(str(amount))),
            )
            if cursor.fetchone():
                raise HTTPException(status_code=409, detail="A payment with the exact same details was just recorded. Duplicate request prevented.")

            new_total_paid = round(previously_paid + amount, 2)
            balance = round(max(due - new_total_paid - advance_applied, 0.0), 2)
            txn_status = "Paid" if balance == 0 else "Partial"

            # Build remarks with actor and idempotency tracking
            rem_parts = []
            if data.idempotency_key and data.idempotency_key.strip():
                rem_parts.append(f"[idemp:{data.idempotency_key.strip()}]")
            rem_parts.append(f"[by:{actor}]")
            if data.remarks and data.remarks.strip():
                rem_parts.append(data.remarks.strip())
            final_remarks = " ".join(rem_parts)[:255]

            name = (data.student_name or "").strip()[:60] or f"Student {data.student_id}"
            cursor.execute(
                """INSERT INTO fee_payments(student_id, student_name, class_name, fee_type, fee_period,
                                            amount_paid, payment_date, payment_mode, status, remarks)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (data.student_id, name, class_key, item["name"], period_key,
                 Decimal(str(amount)), payment_date, data.payment_mode or "Cash", txn_status, final_remarks),
            )
            new_payment_id = cursor.lastrowid

            _log_fee_audit(cursor, actor, "RECORD_PAYMENT", new_payment_id, {
                "student_id": data.student_id,
                "fee_type": item["name"],
                "fee_period": period_key,
                "amount_paid": amount,
                "previously_paid": previously_paid,
                "total_paid_installment": new_total_paid,
                "installment_due": due,
                "remaining_balance": balance,
                "status": txn_status,
                "payment_mode": data.payment_mode or "Cash",
                "payment_date": payment_date.isoformat(),
            })

            connection.commit()
            return {
                "message": "Payment recorded successfully.",
                "payment_id": new_payment_id,
                "amount_paid": amount,
                "total_paid": new_total_paid,
                "remaining_balance": balance,
                "status": txn_status,
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to update student fee payment")
        raise HTTPException(status_code=500, detail="Unable to save the payment.")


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
                "SELECT payment_id, student_id, student_name, fee_type, fee_period, amount_paid, payment_date, status, remarks FROM fee_payments WHERE payment_id = %s",
                (payment_id,),
            )
            payment = cursor.fetchone()
            if not payment:
                raise HTTPException(status_code=404, detail="Payment transaction not found.")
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
            _log_fee_audit(cursor, actor, "REVERSE_TRANSACTION", payment_id, {
                "student_id": payment["student_id"],
                "fee_type": payment["fee_type"],
                "fee_period": payment["fee_period"],
                "amount_paid": float(payment["amount_paid"]),
                "reason": reason,
            })
            connection.commit()
            return {"message": "Payment reversed successfully.", "payment_id": payment_id}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to reverse payment")
        raise HTTPException(status_code=500, detail="Unable to reverse payment.")


@router.get("/fees/audit-logs")
def get_fee_audit_logs(request: Request = None):
    """Admin retrieves the fee audit log history."""
    user = getattr(request.state, "user", None) if request and hasattr(request, "state") else None
    if not user or user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Only administrators can view fee audit logs.")
    with db_cursor(dictionary=True) as (cursor, _):
        cursor.execute("SELECT setting_value FROM school_settings WHERE setting_key = 'fee_audit_logs'")
        row = cursor.fetchone()
        logs = []
        if row and row.get("setting_value"):
            try:
                logs = json.loads(row["setting_value"])
            except Exception:
                logs = []
        return {"audit_logs": list(reversed(logs))}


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
            class_key = _student_class(cursor, data.student_id)
            fee_type = "*"
            if not whole_year:
                items = _class_fee_items(cursor, academic_year, class_key)
                item = next((i for i in items if i["name"].lower() == data.fee_type.strip().lower() and i["frequency"] == "monthly"), None)
                if not item:
                    raise HTTPException(status_code=400, detail="Late fines only apply to a Monthly fee set for the student's class.")
                if not item.get("late_fee") or float(item["late_fee"]) <= 0:
                    raise HTTPException(status_code=400, detail="This fee head does not have late fines configured.")
                fee_type = item["name"]

                if data.waived:
                    # Validate: If student already paid in full on time before due date, no fine was ever charged
                    cursor.execute(
                        """SELECT amount_paid, payment_date FROM fee_payments
                           WHERE student_id = %s AND fee_type = %s AND fee_period = %s AND status IN ('Paid', 'Partial')""",
                        (data.student_id, fee_type, data.period),
                    )
                    paid_txs = cursor.fetchall()
                    due_date = _installment_due(item, date.fromisoformat(f"{data.period}-01"))
                    paid_on_time = sum(float(r["amount_paid"] or 0) for r in paid_txs
                                       if r.get("payment_date") and due_date and r["payment_date"] <= due_date)
                    if paid_on_time >= item["amount"] - 0.005:
                        raise HTTPException(status_code=400, detail="This installment was paid in full on time. No late fine applies.")

            _set_waiver(cursor, data.student_id, academic_year, fee_type, data.period, data.waived, (data.reason or "").strip() or None)
            _log_fee_audit(cursor, actor, "WAIVE_FINE" if data.waived else "UNWAIVE_FINE", data.student_id, {
                "academic_year": academic_year,
                "fee_type": fee_type,
                "period": data.period,
                "waived": data.waived,
                "reason": (data.reason or "").strip() or None,
            })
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
