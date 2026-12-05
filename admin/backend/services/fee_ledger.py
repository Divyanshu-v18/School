"""Receipt-linked student ledger. Callers serialize writers on the student row."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
from fastapi import HTTPException
from services.fee_audit import append as audit

ZERO = Decimal("0.00")
FACTORS = {"yearly": 1, "one_time": 1, "half_yearly": 2, "quarterly": 4}


def lock_student(cur, sid):
    cur.execute(
        "SELECT student_id FROM student_details WHERE student_id=%s FOR UPDATE", (sid,)
    )
    if not cur.fetchone():
        raise HTTPException(404, "Student not found.")


def ledger_rows(cur, year, sid=None, student_ids=None):
    """Read one student, a selected student batch, or the entire school.

    The batch form keeps the ledger engine and query shape intact while allowing
    class-scoped callers to avoid loading unrelated students' financial rows.
    """
    if sid is not None and student_ids is not None:
        raise ValueError("sid and student_ids are mutually exclusive")
    if student_ids is not None:
        student_ids = list(dict.fromkeys(student_ids))
        if not student_ids:
            return defaultdict(lambda: {"payments": [], "allocations": [], "obligations": []})
        placeholders = ",".join(["%s"] * len(student_ids))
        payment_filter = f" AND p.student_id IN ({placeholders})"
        owner_filter = f" AND o.student_id IN ({placeholders})"
        owner = tuple(student_ids)
    elif sid is not None:
        payment_filter = " AND p.student_id=%s"
        owner_filter = " AND o.student_id=%s"
        owner = (sid,)
    else:
        payment_filter = ""
        owner_filter = ""
        owner = ()
    cur.execute(
        """SELECT p.*,s.head_id FROM fee_payments p LEFT JOIN fee_receipt_sources s ON s.payment_id=p.payment_id
        WHERE (s.academic_year=%s OR (s.payment_id IS NULL AND
        (p.fee_period BETWEEN %s AND %s OR p.fee_period=%s OR
         (p.fee_period IS NULL AND p.payment_date BETWEEN %s AND %s))))"""
        + payment_filter
        + " ORDER BY p.payment_date,p.payment_id",
        (
            year,
            year[:4] + "-04",
            year[5:] + "-03",
            "ALL:" + year,
            year[:4] + "-04-01",
            year[5:] + "-03-31",
        )
        + owner,
    )
    grouped = defaultdict(
        lambda: {"payments": [], "allocations": [], "obligations": []}
    )
    for row in cur.fetchall():
        grouped[row["student_id"]]["payments"].append(row)
    cur.execute(
        """SELECT a.*,o.student_id,o.head_id AS destination_head,o.period_key FROM fee_allocations a
        JOIN fee_obligations o USING(obligation_id) WHERE o.academic_year=%s"""
        + owner_filter
        + " ORDER BY a.effective_date,a.allocation_id",
        (year,) + owner,
    )
    for row in cur.fetchall():
        grouped[row["student_id"]]["allocations"].append(row)
    cur.execute(
        "SELECT o.* FROM fee_obligations o WHERE o.academic_year=%s" + owner_filter,
        (year,) + owner,
    )
    for row in cur.fetchall():
        grouped[row["student_id"]]["obligations"].append(row)
    return grouped


def position(cur, sid, year, class_key, items, waivers, today, records=None):
    if records is None:
        records = ledger_rows(cur, year, sid)[sid]
    payments = records["payments"]
    history = records["allocations"]
    held = any(
        p["head_id"] is None and p["status"] in ("Paid", "Partial") for p in payments
    )
    for entry in history:
        entry["after_credit"] = entry["before_credit"] - entry["amount"]
        entry["after_due"] = entry["before_due"] - entry["amount"]
    active = {
        p["payment_id"]: p for p in payments if p["status"] in ("Paid", "Partial")
    }
    receipts = [p for p in active.values() if p["head_id"] is not None]
    balances = {p["payment_id"]: Decimal(str(p["amount_paid"])) for p in receipts}
    held = held or any(
        p["class_name"].strip().upper().removeprefix("CLASS ") != class_key
        for p in receipts
    )
    by_obligation = defaultdict(list)
    for a in history:
        if a["payment_id"] in balances:
            balances[a["payment_id"]] -= a["amount"]
            by_obligation[a["obligation_id"]].append(a)
    snapshots = {(o["head_id"], o["period_key"]): o for o in records["obligations"]}
    obligations = {}
    for item in items:
        monthly = item["frequency"] == "monthly"
        for i in range(12 if monthly else 1):
            first = date(int(year[:4]) + (i >= 9), (3 + i) % 12 + 1, 1)
            period = first.strftime("%Y-%m") if monthly else "ALL:" + year
            key = item["head_id"], period
            obligations[key] = dict(
                head_id=item["head_id"],
                period_key=period,
                class_key=class_key,
                effective_date=first,
                deadline=(
                    first.replace(day=item["due_day"]) if item["due_day"] else None
                ),
                principal=Decimal(str(item["amount"]))
                * FACTORS.get(item["frequency"], 1),
                late_fee=Decimal(str(item["late_fee"] or 0)),
            )
    # A class change or a missing fee head requires review before any automatic use of credit.
    if any(
        o["class_key"] != class_key or k not in obligations
        for k, o in snapshots.items()
    ):
        held = True
    obligations.update(snapshots)
    config = {i["head_id"]: i for i in items}
    if any(p["head_id"] not in config for p in receipts):
        held = True
    labels = {i["head_id"]: i["name"] for i in items}
    rows = sorted(
        obligations.values(), key=lambda o: (o["effective_date"], o["head_id"])
    )
    projected = balances.copy()
    for o in rows:
        parts = by_obligation[o.get("obligation_id")]
        paid = sum((a["amount"] for a in parts), ZERO)
        name = labels.get(o["head_id"], "Archived fee")
        waived = waivers["all"] or (name.lower(), o["period_key"]) in waivers["months"]
        late = o["deadline"] and o["deadline"] < today and not waived
        ontime = sum(
            (
                a["amount"]
                for a in parts
                if o["deadline"] and a["effective_date"] <= o["deadline"]
            ),
            ZERO,
        )
        # During catch-up a credit received before the deadline is effective on
        # the first, even if the cron process runs later. Reserve FIFO cash for
        # earlier periods before deciding if this period incurred a fine.
        if late:
            ontime += sum(
                (
                    projected[p["payment_id"]]
                    for p in receipts
                    if p["head_id"] == o["head_id"]
                    and p["payment_date"] <= o["deadline"]
                ),
                ZERO,
            )
        fine = o["late_fee"] if late and ontime < o["principal"] else ZERO
        # Preserve a collected fine when later backdated cash changes the on-time test.
        fine = max(fine, paid - o["principal"])
        remaining = o["principal"] + fine - paid
        future = o["effective_date"] > today
        sources = [active[a["payment_id"]] for a in parts]
        covered = ZERO
        reserved = ZERO
        if not held:
            for p in receipts:
                if p["head_id"] != o["head_id"]:
                    continue
                amount = min(projected[p["payment_id"]], remaining - reserved)
                if amount > 0:
                    reserved += amount
                    if future:
                        covered += amount
                    projected[p["payment_id"]] -= amount
                    if future:
                        sources.append(p)
        if remaining <= 0:
            status = "Paid"
        elif covered:
            status = "Advance" if covered == remaining else "Partial Advance"
        elif future:
            status = "Upcoming"
        elif o["deadline"] and o["deadline"] < today:
            status = "Overdue"
        elif paid and any(a["kind"] == "direct" for a in parts):
            status = "Partial"
        else:
            status = "Pending"
        item = config.get(o["head_id"], {})
        o.update(
            frequency=item.get("frequency"),
            installments=FACTORS.get(item.get("frequency"), 1),
            unit_amount=item.get("amount"),
            fee_type=name,
            period=o["effective_date"].strftime("%b %Y"),
            amount=o["principal"],
            total_amount=o["principal"],
            total_due=o["principal"] + fine,
            fine=fine,
            fine_waived=waived,
            collectible=remaining-covered,
            collectible_if_waived=max(ZERO,o["principal"]-paid-covered),
            paid_amount=paid,
            advance_applied=covered,
            remaining_balance=remaining,
            status=status,
            due_date=o["deadline"],
            payment_date=sources[0]["payment_date"] if sources else None,
            payment_mode=sources[0]["payment_mode"] if sources else None,
            settlement_dates=[a["effective_date"] for a in parts],
            receipt_ids=[p["payment_id"] for p in sources],
        )
    total = sum((o["total_due"] for o in rows), ZERO)
    due = [o for o in rows if o["effective_date"] <= today]
    settled = sum((o["paid_amount"] for o in rows), ZERO)
    covered = sum((o["advance_applied"] for o in rows), ZERO)
    summary = dict(
        total_fee=total,
        due_to_date=sum((o["total_due"] for o in due), ZERO),
        received_amount=sum(
            (Decimal(str(p["amount_paid"])) for p in active.values()), ZERO
        ),
        paid_amount=settled,
        advance_balance=sum(balances.values(), ZERO),
        pending_amount=total - settled - covered,
        outstanding=sum((o["remaining_balance"] for o in due), ZERO),
        overdue_amount=sum(
            (
                o["remaining_balance"]
                for o in due
                if o["deadline"] and o["deadline"] < today
            ),
            ZERO,
        ),
        transactions=len(active),
        late_fine=sum((o["fine"] for o in rows), ZERO),
    )
    return dict(
        student_id=sid,
        academic_year=year,
        class_key=class_key,
        summary=summary,
        rows=rows,
        payments=payments,
        receipts=receipts,
        balances=balances,
        allocations=history,
        review_required=held,
    )


def snapshot(cur, state, o):
    if not o.get("obligation_id"):
        cur.execute(
            """INSERT INTO fee_obligations(student_id,academic_year,head_id,period_key,class_key,effective_date,deadline,principal,late_fee)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                state["student_id"],
                state["academic_year"],
                o["head_id"],
                o["period_key"],
                o["class_key"],
                o["effective_date"],
                o["deadline"],
                o["principal"],
                o["late_fee"],
            ),
        )
        o["obligation_id"] = cur.lastrowid


def allocate(
    cur,
    state,
    today,
    actor,
    *,
    source=None,
    destination=None,
    limit=None,
    reason=None,
    key=None
):
    if state["review_required"]:
        raise HTTPException(
            409, "Fee history or class assignment requires reconciliation."
        )
    left = limit
    if key:
        source_balance = sum(state["balances"][p["payment_id"]] for p in state["receipts"] if p["head_id"] == source)
        destination_due = sum(o["remaining_balance"] for o in state["rows"] if o["head_id"] == destination and o["effective_date"] <= today)
    for o in state["rows"]:
        if o["effective_date"] > today or (
            destination is not None and o["head_id"] != destination
        ):
            continue
        for p in state["receipts"]:
            pid = p["payment_id"]
            if p["head_id"] != (source if source is not None else o["head_id"]):
                continue
            credit = state["balances"][pid]
            amount = min(credit, o["remaining_balance"])
            if left is not None:
                amount = min(amount, left)
            if amount <= 0:
                continue
            snapshot(cur, state, o)
            effective = today if key else max(o["effective_date"], p["payment_date"])
            kind = (
                "adjustment"
                if key
                else "direct" if effective == p["payment_date"] else "advance"
            )
            cur.execute(
                """INSERT INTO fee_allocations(payment_id,obligation_id,amount,kind,effective_date,actor,reason,request_key,before_credit,before_due)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (
                    pid,
                    o["obligation_id"],
                    amount,
                    kind,
                    effective,
                    actor.get("username") or "collector",
                    reason,
                    ("adj:" + key) if key else "automatic",
                    source_balance if key else credit,
                    destination_due if key else o["remaining_balance"],
                ),
            )
            credit_before=source_balance if key else credit
            due_before=destination_due if key else o["remaining_balance"]
            audit(cur,actor,{"adjustment":"ADJUST_ADVANCE","direct":"ALLOCATE_PAYMENT","advance":"SETTLE_ADVANCE"}[kind],
                  cur.lastrowid,student_id=state["student_id"],payment_id=pid,year=state["academic_year"],
                  previous={"available":credit_before,"outstanding":due_before},
                  updated={"available":credit_before-amount,"outstanding":due_before-amount,"amount":amount,
                           "period":o["period_key"],"effective_date":effective,"source_head":p["head_id"],
                           "destination_head":o["head_id"],"payment_date":p["payment_date"]},reason=reason)
            state["balances"][pid] -= amount
            o["remaining_balance"] -= amount
            if key:
                source_balance -= amount
                destination_due -= amount
            if left is not None:
                left -= amount
    if left:
        raise HTTPException(
            409, "Amount exceeds available source advance or destination outstanding."
        )
