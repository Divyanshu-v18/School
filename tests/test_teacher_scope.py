"""Exercise the HTTP permission boundary against isolated enrollments and assignments."""
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "admin/backend/tests"))
from test_subjects_refactor import test_db, _SQLiteCursorWrapper
import main
from routers import attendance, exams, students, class_settings, teachers, timetable


@pytest.fixture
def school(test_db, monkeypatch):
    db = test_db
    db.executescript("""
        CREATE TABLE IF NOT EXISTS school_settings(setting_key TEXT PRIMARY KEY, setting_value TEXT);
        INSERT INTO school_settings VALUES ('teacher_scope_41',
            '{"teacher_id":1,"assignments":[[12,7],[13,8],[12,9]]}');
        CREATE TABLE class_sections(id INTEGER PRIMARY KEY, class_id INTEGER, section TEXT);
        INSERT INTO class_sections VALUES (7,3,'A'),(8,3,'B'),(9,2,'A');
        INSERT INTO subjects(id,name,normalized_name,code) VALUES
            (1,'Math','math','M'),(2,'History','history','H');
        INSERT INTO teacher_details VALUES (2,'Second teacher');
        INSERT INTO class_subjects(id,class_id,subject_id,teacher_id) VALUES (12,3,1,1),(13,3,2,2);
        INSERT INTO exams(id,name,academic_year) VALUES (4,'Term','2026-2027');
        INSERT INTO exam_classes(exam_id,class_id) VALUES (4,3);
        INSERT INTO exam_class_subjects(exam_id,class_subject_id) VALUES (4,12),(4,13);
        UPDATE student_personal_details SET section='B' WHERE student_id=102;
        INSERT INTO student_details VALUES (103,'Third student');
        INSERT INTO student_personal_details VALUES (103,'ADM103','9','A');
        INSERT INTO results(exam_id,class_subject_id,student_id,marks_obtained,max_marks)
            VALUES (4,13,101,87,100),(4,12,102,64,100);
        CREATE TABLE attendance(attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,student_id INTEGER,student_name TEXT,class_name TEXT,section TEXT,
            date TEXT,status TEXT, UNIQUE(student_id,date));
        CREATE TABLE teacher_attendance(id INTEGER PRIMARY KEY AUTOINCREMENT,teacher_id INTEGER,teacher_name TEXT,post TEXT,date TEXT,
            status TEXT,time_in TEXT,time_out TEXT, UNIQUE(teacher_id,date));
    """)
    original = _SQLiteCursorWrapper.execute
    def execute(cursor, sql, params=()):
        sql = sql.replace(" FOR SHARE", "").replace(" FOR UPDATE", "")
        sql = sql.replace("ON DUPLICATE KEY UPDATE", "ON CONFLICT DO UPDATE SET")
        return original(cursor, sql.replace("VALUES(status)", "excluded.status"), params)
    monkeypatch.setattr(_SQLiteCursorWrapper, "execute", execute)
    for router in (students, attendance, class_settings, teachers, timetable):
        monkeypatch.setattr(router, "db_cursor", exams.db_cursor)
    user = {"id":41, "role":"teacher"}
    monkeypatch.setattr(main, "get_authenticated_user", lambda *args: user.copy())
    return TestClient(main.app), db, user


def test_roster_and_reports(school):
    client, db, user = school
    assert [r["student_id"] for r in client.get("/students").json()] == [101]
    assert client.get("/students?class_name=9").json() == []
    for sid in [102, 103]:
        for path in (f"/exams/4/students/{sid}/report", f"/students/{sid}/marks"):
            assert client.get(path).status_code == 403
    assert client.get("/exams/4/students/101/report").json()["total_obtained"] == 87
    assert client.get("/students/101/marks").json()[0]["subject"] == "History"
    assert client.get("/exams/4/results").json() == []  # Only the other subject has marks in section A.
    assert [r["student_id"] for r in client.get("/exams/4/result-sheet?class_id=3&class_subject_id=12").json()["students"]] == [101]
    user["role"] = "admin"
    assert len(client.get("/students").json()) == 3
    assert client.get("/students/102/marks").status_code == 200


@pytest.mark.parametrize("account,subject,section", [(41,12,"A"), (42,13,"B")])
def test_teacher_metadata(school, account, subject, section):
    client, db, user = school
    db.execute("INSERT INTO staff_employees VALUES (2,'teaching')")
    db.execute("""INSERT INTO school_settings VALUES ('teacher_scope_42','{"teacher_id":2,"assignments":[[13,8]]}')""")
    db.commit()
    user["id"] = account
    assert [r["id"] for r in client.get("/classes").json()] == [3]
    assert client.get("/settings/classes").json()[0]["sections"] == [section]
    assert [r["id"] for r in client.get("/classes/3/subjects").json()] == [subject]
    assert len(client.get("/subjects").json()) == 1
    assert client.get("/exams").json()[0]["subjects_count"] == 1
    assert client.get("/exams/4").json()["class_subjects"][0]["class_subject_id"] == subject
    assert [r["class_subject_id"] for r in client.get("/exams/4/class-subjects").json()] == [subject]
    assert client.get("/timetable?class_name=9&section=B").status_code == 403
    other = 2 if account == 41 else 1
    assert client.get(f"/teachers/{other}/academic").status_code == 403


def test_unbound_teacher_metadata(school):
    client, _, user = school
    user["id"] = 99
    paths = ("/subjects", "/classes", "/classes/3/subjects", "/settings/classes",
             "/exams", "/exams/4", "/exams/4/class-subjects", "/exams/4/results",
             "/teachers/1/academic", "/timetable", "/attendance")
    for path in paths:
        assert client.get(path).status_code == 403, path


def test_marks(school):
    client, db, user = school
    def save(subject, ids, grade):
        return client.post("/exams/4/results/batch", json={"class_subject_id": subject,
            "entries":[{"student_id":sid,"marks_obtained":grade} for sid in ids]}).status_code
    assert save(12,[101],80) == 200
    assert save(12,[101],82) == 200
    assert save(13,[101],90) == 403
    for sid in [102,103]:
        assert save(12,[101,sid],91) == 403
    assert db.execute("SELECT marks_obtained FROM results WHERE student_id=101 ORDER BY class_subject_id").fetchall() == [(82,),(87,)]
    user["role"] = "admin"
    assert save(13,[102],80) == 200


def test_attendance(school):
    client, db, user = school
    first = dict(student_id=101,student_name="supplied",class_name="10",section="A",date="2025-01-10",status="Present")
    def save(records):
        return client.post("/attendance",json=records).status_code
    assert save([first]) == 200
    for other in [dict(student_id=102,section="B"),dict(student_id=103,class_name="9"),dict(section="B")]:
        assert save([first | {"status":"Absent"},first | other]) == 403
    assert db.execute("SELECT status,student_name FROM attendance").fetchall() == [("Present","Aarav Verma")]
    user["role"]="admin"
    assert save([first | {"student_id":102,"section":"B"}]) == 200
    assert len(client.get("/attendance").json()) == 2
    user["role"]="teacher"
    assert [r["student_id"] for r in client.get("/attendance").json()] == [101]


def test_teacher_attendance_and_missing_bindings(school):
    client, db, user = school
    own=dict(teacher_id=1,teacher_name="Fixture",status="Present",date="2025-01-10")
    assert client.post("/teacher-attendance",json=[own,own | {"teacher_id":2}]).status_code == 403
    assert db.execute("SELECT COUNT(*) FROM teacher_attendance").fetchone() == (0,)
    assert client.post("/teacher-attendance",json=[own]).status_code == 200
    assert client.get("/teacher-attendance").json()[0]["teacher_id"] == 1
    assert client.get("/teacher-attendance?teacher_id=2").status_code == 403
    user["id"]=99
    assert client.get("/teacher-attendance?teacher_id=1").status_code == 403
    for value in ('{}','invalid','{"teacher_id":999}','{"teacher_id":1,"assignments":[]}'):
        db.execute("INSERT OR REPLACE INTO school_settings VALUES ('teacher_scope_99',?)",(value,))
        db.commit()
        assert client.get("/students").status_code == 403
