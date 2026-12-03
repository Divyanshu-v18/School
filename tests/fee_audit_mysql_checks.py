"""Checks for the disposable schema built by verify_fee_mysql."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json


def verify(client, database, student, year):
    from services.fee_audit import append, clocks
    from import_fee_audit import import_history

    def write(worker):
        with database.db_cursor(dictionary=True) as (cur, _):
            cur.execute("SET time_zone='+03:00'")
            for seq in range(150):
                append(cur, {"id": worker, "role": "admin"}, "TEST_RETENTION", seq,
                       previous={"step": seq}, updated={"step": seq + 1})

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(write, range(8)))

    with database.db_cursor(dictionary=True) as (cur, _):
        cur.execute("SELECT * FROM fee_audit_logs WHERE action='TEST_RETENTION'")
        rows = cur.fetchall()
        assert len(rows) == 1200
        assert {(r["actor_id"], r["entity_id"]) for r in rows} == {
            (worker, seq) for worker in range(8) for seq in range(150)}
        assert any(r["event_utc"].microsecond for r in rows)
        utc, ist = clocks(rows[0]["event_utc"])
        assert datetime.fromisoformat(utc).replace(tzinfo=None) + timedelta(hours=5, minutes=30) == datetime.strptime(ist, "%Y-%m-%d %H:%M:%S.%f IST")
        old = {"action": "RECORD_PAYMENT", "entity_id": 1000000, "timestamp": "2020-01-01T08:01:02.123456+05:30"}
        raw = json.dumps([old, old, dict(old, timestamp="2020-01-02")])
        cur.execute("INSERT INTO school_settings(setting_key,setting_value) VALUES ('fee_audit_logs',%s)", (raw,))
        assert import_history(cur) == (3, 3)
        assert import_history(cur) == (3, 0)
        cur.execute("SELECT event_utc FROM fee_audit_logs WHERE legacy_key IS NOT NULL ORDER BY audit_id")
        assert [r["event_utc"] for r in cur.fetchall()] == [datetime(2020,1,1,2,31,2,123456)] * 2 + [None]
        cur.execute("SELECT payment_id FROM fee_payments WHERE student_id=%s ORDER BY payment_id LIMIT 1", (student,))
        pid = cur.fetchone()["payment_id"]
        cur.execute("""CREATE TRIGGER test_audit_failure BEFORE INSERT ON fee_audit_logs FOR EACH ROW
            BEGIN IF NEW.reason='simulate rollback' THEN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='fixture failure'; END IF; END""")

    url = f"/fees/student-payments/{pid}/reverse"
    assert client.post(url, json={"reason": "simulate rollback"}).status_code == 500
    assert client.post(url, json={"reason": "verified correction"}).status_code == 200
    history = client.get("/fees/student-payments", params={"student_id": student, "academic_year": year}).json()
    receipt = next(p for p in history["payments"] if p["payment_id"] == pid)
    events = receipt["audit_history"]
    assert [e["action"] for e in events].count("RECORD_PAYMENT") == 1
    reversals = [e for e in events if e["action"] == "REVERSE_TRANSACTION"]
    assert len(reversals) == 1
    reversal = reversals[0]
    assert reversal["previous_values"]["status"] != "Pending"
    assert reversal["updated_values"]["status"] == "Pending"
    assert reversal["updated_values"]["payment_date"] == receipt["payment_date"]
    assert reversal["ist"].endswith(" IST")
    print("Audit retention, concurrent writers, precision, import, rollback and receipt history passed.")
