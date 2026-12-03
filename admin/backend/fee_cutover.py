"""Report historical receipts, or apply an owner-reviewed opening manifest."""

import argparse
import hashlib
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from database import DB_NAME, db_cursor
from routers.fees import _ledger, _valid_year, _period_keys
from services.fee_audit import append as audit
from services.fee_ledger import lock_student, snapshot


def inventory():
    with db_cursor(dictionary=True) as (cur, _):
        cur.execute(
            """SELECT p.student_id,p.payment_id,p.amount_paid,p.payment_date,p.fee_type,p.fee_period,p.status,
                    s.payment_id IS NULL AS requires_mapping FROM fee_payments p
                    LEFT JOIN fee_receipt_sources s USING(payment_id) ORDER BY p.student_id,p.payment_id"""
        )
        students={}
        for row in cur.fetchall():
            account=students.setdefault(row["student_id"],dict(student_id=row["student_id"],received=Decimal(0),unclassified=Decimal(0),receipts=[]))
            account["receipts"].append(row)
            if row["status"] in ("Paid","Partial"):
                account["received"]+=row["amount_paid"]
                if row["requires_mapping"]:account["unclassified"]+=row["amount_paid"]
        return list(students.values())


def apply(entries, cutoff):
    # One transaction for the reviewed batch. Skip an identical opening, refuse conflicts.
    with db_cursor(dictionary=True) as (cur, _):
        for entry in sorted(entries, key=lambda e: (e["student_id"], e["payment_id"])):
            sid, pid, year, head = (
                entry["student_id"],
                entry["payment_id"],
                _valid_year(entry["academic_year"]),
                entry["head_id"],
            )
            lock_student(cur, sid)
            cur.execute(
                "SELECT * FROM fee_payments WHERE payment_id=%s AND student_id=%s FOR UPDATE",
                (pid, sid),
            )
            p = cur.fetchone()
            if (
                not p
                or p["status"] == "Pending"
                or p["payment_date"] > cutoff
                or p["amount_paid"] != Decimal(entry["receipt_amount"])
            ):
                raise ValueError("Receipt inconsistent with reviewed opening")
            if p["fee_period"] and p["fee_period"] not in _period_keys(
                int(year[:4]), year
            ):
                raise ValueError("Receipt period conflicts with academic year")
            if not entry["evidence"].strip():
                raise ValueError("Opening provenance required")
            cur.execute("SELECT * FROM fee_receipt_sources WHERE payment_id=%s", (pid,))
            prior = cur.fetchone()

            token = hashlib.sha256(
                (cutoff.isoformat() + json.dumps(entry, sort_keys=True)).encode()
            ).hexdigest()
            if prior:
                if prior["request_key"] == token:
                    continue
                raise ValueError("Conflicting receipt mapping")
            state = _ledger(cur, sid, year)
            if (
                state["class_key"] != entry["class_key"]
                or p["class_name"].upper() != entry["class_key"].upper()
            ):
                raise ValueError("Historical class requires individual review")
            obligations = {
                o["period_key"]: o for o in state["rows"] if o["head_id"] == head
            }
            if not obligations:
                raise ValueError("Unrecognized historical fee head")
            cur.execute(
                "INSERT INTO fee_receipt_sources(payment_id,student_id,academic_year,head_id,request_key) VALUES (%s,%s,%s,%s,%s)",
                (pid, sid, year, head, token),
            )
            credit = p["amount_paid"]
            for row in entry["opening_allocations"]:
                o = obligations[row["period"]]
                effective = date.fromisoformat(row["effective_date"])
                amount = Decimal(row["amount"])
                if (
                    not max(o["effective_date"], p["payment_date"])
                    <= effective
                    <= cutoff
                    or amount <= 0
                    or amount != amount.quantize(Decimal(".01"))
                    or amount > min(credit, o["remaining_balance"])
                ):
                    raise ValueError(
                        "Opening allocation inconsistent with receipt or obligation"
                    )
                snapshot(cur, state, o)
                cur.execute(
                    """INSERT INTO fee_allocations(payment_id,obligation_id,amount,kind,effective_date,actor,reason,request_key,before_credit,before_due)
                    VALUES (%s,%s,%s,'opening',%s,'owner-cutover',%s,%s,%s,%s)""",
                    (
                        pid,
                        o["obligation_id"],
                        amount,
                        effective,
                        entry["evidence"],
                        token,
                        credit,
                        o["remaining_balance"],
                    ),
                )
                audit(cur,{"username":"owner-cutover","role":"system"},"OPENING_ALLOCATION",cur.lastrowid,
                      student_id=sid,payment_id=pid,year=year,previous={"credit":credit,"due":o["remaining_balance"]},
                      updated={"credit":credit-amount,"due":o["remaining_balance"]-amount,"period":row["period"],
                               "effective_date":effective},reason=entry["evidence"])
                credit -= amount
                o["remaining_balance"] -= amount
            audit(cur,{"username":"owner-cutover","role":"system"},"CLASSIFY_RECEIPT",pid,student_id=sid,payment_id=pid,year=year,updated={"head_id":head,"verified_advance":credit},reason=entry["evidence"])
            if credit != Decimal(entry["verified_advance"]):
                raise ValueError("Opening credit does not reconcile")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply-reviewed", type=Path)
    parser.add_argument("--database")
    parser.add_argument("--cutoff", type=date.fromisoformat)
    args = parser.parse_args()
    if args.apply_reviewed:
        if args.database != DB_NAME or not args.cutoff:
            parser.error("Confirm configured database and cutoff")
        apply(json.loads(args.apply_reviewed.read_text()), args.cutoff)
    else:
        print(json.dumps(inventory(), default=str, indent=2))
