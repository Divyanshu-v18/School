"""Run with the backend Python on a dedicated, disposable, local MySQL socket."""

import argparse
import os
from pathlib import Path
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from fastapi.testclient import TestClient
from mysql.connector import pooling

ROOT = Path(__file__).resolve().parents[1]


def run(socket):
    name = "fee_qa_" + secrets.token_hex(6)
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "Database/initialize.py"),
            "--socket",
            str(socket),
            "--database",
            name,
            "--user",
            "root",
        ],
        check=True,
    )
    password = secrets.token_urlsafe()
    origin = "http://127.0.0.1:5500"
    os.environ.update(
        DB_HOST="127.0.0.1",
        DB_PORT="1",
        DB_USER="root",
        DB_PASSWORD="fixture",
        DB_NAME=name,
        CORS_ALLOWED_ORIGINS=origin,
        SESSION_COOKIE_SECURE="false",
        SESSION_COOKIE_SAMESITE="lax",
    )
    sys.path.insert(0, str(ROOT / "admin/backend"))
    import database, main
    from routers import fees

    database._POOL = pooling.MySQLConnectionPool(
        pool_name="feeqa",
        pool_size=8,
        unix_socket=str(socket),
        user="root",
        database=name,
    )
    from setup_first_admin import create_first_admin
    username = "audit@example.invalid"
    create_first_admin(f"127.0.0.1:1/{name}", username, password, "Fixture administrator")
    fees._today = lambda: date(2026, 4, 10)
    year = "2026-2027"
    with TestClient(main.app, headers={"Origin": origin}) as client:

        def request(method, path, body=None):
            response = client.request(method, path, json=body)
            response.raise_for_status()
            return response.json()

        request(
            "POST",
            "/api/auth/login",
            dict(
                username=username, password=password, role="admin"
            ),
        )
        key = "X-Academic-Session-Revision"
        assert client.get("/settings/academic-session").status_code == 409
        def initialize():
            return client.post("/settings", json={"academic_year": year}, headers={key:"0"}).status_code
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(lambda _: initialize(), range(2))) == [200, 409]
        original = request("GET", "/settings/academic-session")["session_revision"]
        client.headers[key] = original
        request("POST", "/settings", {"academic_year":"2025-2026"})
        client.headers[key] = request("GET", "/settings/academic-session")["session_revision"]
        request("POST", "/settings", {"academic_year":year})
        assert client.post("/settings",json={"academic_year":year},headers={key:original}).status_code == 409
        client.headers[key] = request("GET", "/settings/academic-session")["session_revision"]
        request("POST", "/settings/classes", dict(name="8", sections=["A"]))

        def admit(i):
            return request(
                "POST",
                "/students",
                dict(
                    full_name=f"Test student {i}",
                    date_of_birth="2011-01-01",
                    gender="Other",
                    category="General",
                    blood_group="O+",
                    admission_date="2026-04-01",
                    admission_no=f"QA0{i}",
                    aadhar_no_last_four=str(1000 + i),
                    apaar_no=str(123456789010 + i),
                    pen_no=str(12345678900 + i),
                    bpl="NO",
                    class_name="8",
                    section="A",
                    father_name="Test parent",
                    mother_name="Test parent",
                    father_aadhar_last_four=str(2000 + i),
                    mother_aadhar_last_four=str(3000 + i),
                    street="QA",
                    city="QA",
                    state="QA",
                    pincode="123456",
                ),
            )["student_id"]

        a, b = admit(1), admit(2)
        heads = request("GET", "/fees/heads?academic_year=" + year)
        tuition = next(h for h in heads if h.get("system_code") == "MONTHLY_FEE")

        def structure(head_id, amount):
            request(
                "PUT",
                "/fees/structures/bulk",
                dict(
                    academic_year=year,
                    items=[dict(class_name="8", head_id=head_id, amount=amount)],
                ),
            )

        structure(tuition["head_id"], 1000)
        for student, amount, expected in [
            (a, 3000, (3000, 1000, 2000, 1000, 1)),
            (b, 500, (3500, 1500, 2000, 500, 2)),
        ]:
            body = dict(
                student_id=student,
                academic_year=year,
                fee_type=tuition["name"],
                period="2026-04",
                status="Partial",
                amount_paid=amount,
                idempotency_key=f"test-{student}",
            )
            with ThreadPoolExecutor(2) as pool:
                replies = list(
                    pool.map(
                        lambda _: request("PUT", "/fees/student-payments", body),
                        range(2),
                    )
                )
            assert replies[0] == replies[1]
            assert replies[0]["amount_paid"] == amount
            path = "/fees/student-payments"
            assert client.put(path, json={k:v for k,v in body.items() if k!="idempotency_key"}).status_code==422
            for changed in ({"amount_paid":1},{"fee_type":"Transport"},{"period":"2026-05"},
                            {"academic_year":"2027-2028"},{"payment_mode":"UPI"},{"remarks":"changed"},
                            {"student_id":b if student==a else a},{"waive_fine":False},{"status":"Paid"},
                            {"payment_date":"2026-04-09"}):
                assert client.put(path,json=body|changed).status_code==409, changed
            history=request("GET",f"{path}?student_id={student}&academic_year={year}")
            assert len(history["allocations"])==1 and len(history["payments"])==1
            if student==b:
                assert history["summary"]["outstanding"]==500 and history["summary"]["advance_balance"]==0
            assert request("PUT",path,body)==replies[0]
            summary = request("GET", "/fees/overview?academic_year=" + year)["summary"]
            row = request("GET", "/fees/payment-records?academic_year=" + year)[
                "classes"
            ][0]
            keys = (
                "received_amount",
                "paid_amount",
                "advance_balance",
                "outstanding",
                "transactions",
            )
            for data in (row, summary):
                assert tuple(data[k] for k in keys) == expected, data
            assert summary["due_to_date"] == 2000
            people = request(
                "GET", "/fees/class-students?class_key=8&academic_year=" + year
            )["students"]
            assert sum(p["outstanding"] for p in people) == expected[3]
            assert request("GET", "/admin/dashboard-stats")["fee_summary"] == summary
        for title, freq, amount in [
            ("Transport", "monthly", 500),
            ("Admission", "one_time", 1000),
        ]:
            hid = request(
                "POST",
                "/fees/heads?academic_year=" + year,
                dict(name=title, frequency=freq),
            )["head_id"]
            structure(hid, amount)
            if title == "Transport":
                transport = hid

        def student():
            return request(
                "GET", f"/fees/student-payments?student_id={a}&academic_year={year}"
            )

        assert student()["summary"]["outstanding"] == 1500
        adjustment = dict(
            student_id=a,
            academic_year=year,
            source_head=tuition["head_id"],
            destination_head=transport,
            amount="500.00",
            reason="Synthetic transfer",
            request_key="adjust-once",
        )
        preview = request("POST", "/fees/advance-adjustments/preview", adjustment)
        adjustment["preview_revision"] = preview["session_revision"]
        with ThreadPoolExecutor(2) as pool:
            list(
                pool.map(
                    lambda _: request("POST", "/fees/advance-adjustments", adjustment),
                    range(2),
                )
            )
        s = student()["summary"]
        assert (
            s["advance_balance"],
            s["outstanding"],
            s["received_amount"],
            s["transactions"],
        ) == (1500, 1000, 3000, 1)
        fees._today = lambda: date(2026, 6, 1)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _: request("POST", "/fees/reconcile"), range(2)))
        state = student()
        assert state["summary"]["advance_balance"] == 0
        assert (
            len(state["payments"]) == 1
            and state["payments"][0]["payment_date"] == "2026-04-10"
        )
        assert state["summary"]["paid_amount"] == 3000
        # Concurrent use of one key for *different* students races different
        # student locks. The school-wide unique index must roll back the loser.
        collision = dict(academic_year=year, fee_type=tuition["name"], period="2026-06",
                         status="Partial", amount_paid="1.01", idempotency_key="cross-owner")
        with database.db_cursor() as (cur, _):
            cur.execute("SELECT COUNT(*),SUM(amount_paid) FROM fee_payments")
            count_before, cash_before = cur.fetchone()
        with ThreadPoolExecutor(2) as pool:
            statuses = list(pool.map(lambda sid: client.put(
                "/fees/student-payments", json=collision | {"student_id": sid}
            ).status_code, (a, b)))
        assert sorted(statuses) == [200, 409]
        with database.db_cursor() as (cur, _):
            cur.execute("SELECT COUNT(*),SUM(amount_paid) FROM fee_payments")
            from decimal import Decimal
            assert cur.fetchone() == (count_before + 1, cash_before + Decimal("1.01"))
        from fee_audit_mysql_checks import verify
        verify(client, database, b, year)
        from academic_session_mysql_checks import verify_sessions
        verify_sessions(client, database, year)
    print(f"MySQL reconciliation assertions passed in {name}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--socket", required=True, type=Path)
    run(parser.parse_args().socket)
