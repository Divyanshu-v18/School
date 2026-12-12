"""Additional assertions for the disposable database in verify_fee_mysql.py."""
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import secrets
from fastapi.testclient import TestClient
from mysql.connector import Error
from services.academic_session import change, resolve


def verify_sessions(client, database, year):
    key = "X-Academic-Session-Revision"
    old = client.headers[key]

    def send(method, path, body=None, expected=200, headers=None):
        response = client.request(method, path, json=body, headers=headers)
        assert response.status_code == expected, (path, response.status_code, response.text)
        return response.json()

    def snapshot():
        tables = ("fee_payments", "fee_allocations", "fee_receipt_sources", "fee_obligations",
                  "fee_audit_logs", "fee_structure", "fee_fine_waivers", "salary_payments",
                  "salary_audit_logs", "exams", "results", "exam_classes", "exam_class_subjects")
        with database.db_cursor() as (cur, _):
            rows = {}
            for table in tables:
                cur.execute("SELECT * FROM " + table + " ORDER BY 1")
                rows[table] = cur.fetchall()
            return rows

    with database.db_cursor() as (cur, _):
        cur.execute("SELECT id FROM classes WHERE name='8'")
        cid = cur.fetchone()[0]
        cur.execute("INSERT INTO subjects(name,normalized_name,code) VALUES ('Fixture','fixture','FIX')")
        cur.execute("INSERT INTO class_subjects(class_id,subject_id) VALUES (%s,%s)",(cid,cur.lastrowid))
        csid = cur.lastrowid
        cur.execute("SELECT MIN(student_id) FROM student_personal_details WHERE class='8'")
        sid = cur.fetchone()[0]
        cur.execute("INSERT INTO exams(name) VALUES ('Unassigned fixture')")
        unassigned = cur.lastrowid
        cur.execute("INSERT INTO exams(name,academic_year) VALUES ('Older fixture','2025-26')")
        past = cur.lastrowid
        cur.execute("INSERT INTO staff_employees(staff_key,category,profile) VALUES "
                    "('fixture','non_teaching',JSON_OBJECT('full_name','Fixture'))")
        cur.execute("INSERT INTO salary_heads(code,name,component_type) VALUES ('fixture','Fixture','earning')")
        cur.execute("INSERT INTO salary_staff_components(staff_key,head_id,amount) VALUES ('fixture',%s,1000)", (cur.lastrowid,))

    exam = {"name":"Current fixture","class_ids":[cid]}
    eid = send("POST","/exams",exam)["id"]
    send("PUT",f"/exams/{eid}",exam)
    marks = {"class_subject_id":csid,"entries":[{"student_id":sid,"marks_obtained":70}]}
    send("POST",f"/exams/{eid}/results/batch",marks)
    assert send("GET",f"/exams/{eid}/students/{sid}/report")["total_obtained"] == 70
    duplicate = send("POST",f"/exams/{eid}/duplicate",{"name":"Copy"})["id"]
    send("DELETE",f"/exams/{duplicate}")
    send("GET",f"/exams/{unassigned}",expected=409)
    payment = dict(staff_key="fixture", period="2026-04", status="Paid", payment_date="2026-04-15", payment_mode="Cash")
    send("PUT","/salary/payroll",payment)
    bulk = dict(period="2026-05",payment_date="2026-05-15",payment_mode="Cash")
    assert send("POST","/salary/disburse",bulk)["paid"] >= 1
    send("GET","/salary/payroll?period=2026-03",expected=409)
    send("GET","/salary/payroll?period=2027-03")
    send("GET","/salary/payroll?period=2027-04",expected=409)
    before = snapshot()
    password = secrets.token_urlsafe()
    username = "fixture.staff@example.invalid"
    send("POST","/api/auth/users",dict(username=username,password=password,display_name="Fixture",role="staff"))
    with TestClient(client.app, headers={"Origin":client.headers["Origin"]}) as staff:
        assert staff.post("/api/auth/login",json=dict(username=username,password=password,role="staff")).status_code == 200
        assert staff.get("/settings/academic-session").json()["session_revision"] == old
        assert staff.post("/settings",json={"academic_year":"2025-2026"}).status_code == 403
        assert staff.get("/settings").status_code == 403
        stale_payment = dict(student_id=1,academic_year=year,fee_type="Monthly Fee",period="2026-04",status="Paid",idempotency_key="staff-stale")
        assert staff.put("/fees/student-payments",json=stale_payment).status_code == 409
    send("POST","/settings",{"academic_year":"2025-2026"})
    client.headers[key] = send("GET","/settings/academic-session")["session_revision"]
    assert send("GET","/admin/dashboard-stats")["fee_academic_year"] == "2025-2026"
    assert past in {e["id"] for e in send("GET","/exams")}
    send("DELETE",f"/exams/{eid}",expected=409)
    send("PUT",f"/exams/{past}",exam,409,{key:old})
    send("POST",f"/exams/{past}/results/batch",{"class_subject_id":1,"entries":[{"student_id":1,"marks_obtained":1}]},409,{key:old})
    send("PUT","/salary/payroll",payment,409,{key:old})
    send("POST","/salary/disburse",bulk,409,{key:old})
    for method, path, body in (
        ("PUT","/fees/student-payments",dict(student_id=1,fee_type="Monthly Fee",period="2026-04",status="Paid",idempotency_key="stale-test")),
        ("PUT","/fees/student-fine-waiver",dict(student_id=1,fee_type="*",period="ALL",waived=True)),
        ("PUT","/fees/structures/bulk",dict(items=[dict(class_name="8",head_id=1,amount=22)])),
        *(( "POST","/fees/advance-adjustments"+suffix,dict(student_id=1,source_head=1,destination_head=2,amount=1,reason="Fixture",request_key="fixture-key")) for suffix in ("","/preview")),
    ):
        detail = send(method,path,dict(body,academic_year=year),409,{key:old})
        assert detail["detail"]["code"]=="academic_session_conflict"
    assert before == snapshot()
    assert send("GET","/fees/overview")["academic_year"] == "2025-2026"
    send("POST","/fees/heads",{"name":"Earlier fixture","frequency":"monthly"})

    def competing_switch():
        with database.db_cursor(dictionary=True) as (cur, _):
            cur.execute("SET SESSION innodb_lock_wait_timeout=1")
            change(cur,year,client.headers[key])
    with database.db_cursor(dictionary=True) as (cur, _):
        resolve(cur,lock=True)
        with ThreadPoolExecutor(1) as pool:
            try:
                pool.submit(competing_switch).result(timeout=10)
            except Error as exc:
                assert exc.errno == 1205
            else:
                raise AssertionError("Settings switched during a locked transaction")
    send("POST","/settings",{"academic_year":year})
    assert send("GET","/settings/academic-session")["session_revision"] != old
    client.headers[key] = send("GET","/settings/academic-session")["session_revision"]
    from routers import salary, fees
    audit = salary._audit
    def contested_audit(*args, **kwargs):
        with ThreadPoolExecutor(1) as pool:
            try:
                pool.submit(competing_switch).result(timeout=10)
            except Error as exc:
                assert exc.errno == 1205
            else:
                raise AssertionError("Concurrent Settings update escaped payroll lock")
        return audit(*args, **kwargs)
    with patch.object(salary, "_audit", contested_audit):
        send("PUT","/salary/payroll",payment)
    summary = send("GET","/fees/overview")["summary"]
    overview = fees.fee_overview_from_cursor
    def switch_during_snapshot(cursor, selected):
        send("POST","/settings",{"academic_year":"2025-2026"})
        assert resolve(cursor)["academic_year"] == year
        return overview(cursor, selected)
    with patch.object(fees, "fee_overview_from_cursor", switch_during_snapshot):
        dashboard = send("GET","/admin/dashboard-stats")
        assert dashboard["academic_year"] == year and dashboard["fee_summary"] == summary
    with database.db_cursor() as (cur, _):
        cur.execute("UPDATE school_settings SET setting_value='bad' WHERE setting_key='academic_year'")
    assert send("GET","/settings/academic-session",expected=409)["detail"]["code"] == "academic_session_unconfigured"
    send("POST","/settings",{"academic_year":"2026-29"},422)
    send("POST","/settings",{"school_name":"Fixture school"})
    assert send("GET","/settings")["school_name"] == "Fixture school"
    print("MySQL financial, payroll, exam, historical preservation and session-lock checks passed.")
