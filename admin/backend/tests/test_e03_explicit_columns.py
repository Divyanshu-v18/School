"""Focused regression tests for E03 — Explicit Column Projection in Attendance & Exams."""

import json
import os
import re
import sqlite3
import sys
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_NAME", "test_db")
os.environ.setdefault("ADMIN_USERNAME", "admin@test.local")
os.environ.setdefault("ADMIN_PASSWORD", "TestAdminPass123!")

import main  # noqa: E402
import routers.attendance as attendance_router  # noqa: E402
import routers.exams as exams_router  # noqa: E402


def _normalize_sqlite_params(params):
    def _conv(v):
        if isinstance(v, datetime):
            return v.isoformat(sep=" ")
        if isinstance(v, date):
            return v.isoformat()
        return v
    if isinstance(params, dict):
        return {k: _conv(v) for k, v in params.items()}
    if isinstance(params, list):
        return [_conv(v) for v in params]
    return tuple(_conv(v) for v in params)


class _CursorWrapper:
    def __init__(self, cur, dictionary=False):
        self._cur = cur
        self._dictionary = dictionary
        self.lastrowid = None
        self.rowcount = 0

    def execute(self, query, params=()):
        q = query.replace("%s", "?")
        q = re.sub(r"\s+FOR\s+(UPDATE|SHARE)\b", "", q, flags=re.IGNORECASE)
        self._cur.execute(q, _normalize_sqlite_params(params))
        self.lastrowid = self._cur.lastrowid
        self.rowcount = self._cur.rowcount

    def fetchone(self):
        row = self._cur.fetchone()
        if row is None:
            return None
        return dict(row) if self._dictionary else tuple(row)

    def fetchall(self):
        rows = self._cur.fetchall()
        return [dict(r) for r in rows] if self._dictionary else [tuple(r) for r in rows]

    def close(self):
        self._cur.close()


class _ConnWrapper:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self, dictionary=False):
        return _CursorWrapper(self._conn.cursor(), dictionary=dictionary)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()


@pytest.fixture
def e03_env(monkeypatch, tmp_path):
    db_file = tmp_path / "e03_test.sqlite"
    conn = sqlite3.connect(str(db_file), check_same_thread=False)
    conn.row_factory = sqlite3.Row

    conn.executescript(
        """
        CREATE TABLE school_settings (
            setting_id INTEGER PRIMARY KEY AUTOINCREMENT,
            setting_key TEXT UNIQUE NOT NULL,
            setting_value TEXT NOT NULL
        );
        CREATE TABLE classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            display_name TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE class_sections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_id INTEGER NOT NULL,
            section TEXT NOT NULL
        );
        CREATE TABLE teacher_details (
            teacher_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL
        );
        CREATE TABLE staff_employees (
            employee_id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            teacher_id INTEGER NULL
        );
        CREATE TABLE subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT NOT NULL
        );
        CREATE TABLE class_subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            teacher_id INTEGER NULL
        );
        CREATE TABLE student_personal_details (
            student_id INTEGER PRIMARY KEY,
            class TEXT,
            section TEXT
        );
        CREATE TABLE attendance (
            attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            student_name TEXT NOT NULL,
            class_name TEXT NOT NULL,
            section TEXT NOT NULL,
            date TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE teacher_attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            teacher_id INTEGER NOT NULL,
            teacher_name TEXT NOT NULL,
            post TEXT,
            date TEXT NOT NULL,
            status TEXT,
            time_in TEXT,
            time_out TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            academic_year TEXT,
            term TEXT,
            start_date TEXT,
            end_date TEXT,
            default_max_marks INTEGER NOT NULL DEFAULT 100,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE exam_classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL,
            class_id INTEGER NOT NULL
        );
        CREATE TABLE exam_class_subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL,
            class_subject_id INTEGER NOT NULL,
            max_marks INTEGER,
            is_active INTEGER NOT NULL DEFAULT 1
        );
        """
    )

    conn.execute("INSERT INTO classes (id, name, display_name, sort_order) VALUES (1, '10', 'Class 10', 1)")
    conn.execute("INSERT INTO class_sections (id, class_id, section) VALUES (10, 1, 'A'), (11, 1, 'B')")
    conn.execute("INSERT INTO teacher_details (teacher_id, full_name) VALUES (1, 'Priya'), (2, 'Rohan')")
    conn.execute("INSERT INTO staff_employees (employee_id, category, teacher_id) VALUES (1, 'teaching', 1), (2, 'teaching', 2)")
    conn.execute("INSERT INTO subjects (id, name, code) VALUES (1, 'Math', 'MATH')")
    conn.execute("INSERT INTO class_subjects (id, class_id, subject_id, teacher_id) VALUES (1, 1, 1, 1)")
    conn.execute("INSERT INTO student_personal_details (student_id, class, section) VALUES (101, '10', 'A'), (102, '10', 'B')")
    conn.execute(
        "INSERT INTO school_settings (setting_key, setting_value) VALUES (?, ?)",
        ("teacher_scope_2", json.dumps({"teacher_id": 1, "assignments": [[1, 10]]})),
    )

    conn.execute(
        "INSERT INTO attendance (student_id, student_name, class_name, section, date, status) VALUES "
        "(101, 'Aarav', '10', 'A', '2026-12-05', 'Present'),"
        "(102, 'Diya', '10', 'B', '2026-12-05', 'Absent')"
    )
    conn.execute(
        "INSERT INTO teacher_attendance (teacher_id, teacher_name, post, date, status, time_in, time_out) VALUES "
        "(1, 'Priya', 'TGT', '2026-12-05', 'Present', '08:00', '14:00'),"
        "(2, 'Rohan', 'PGT', '2026-12-05', 'Present', '08:05', '14:05')"
    )
    conn.execute(
        "INSERT INTO exams (id, name, academic_year, term, start_date, end_date, default_max_marks) VALUES "
        "(1, 'Mid Term', '2026-2027', 'Term 1', '2026-10-01', '2026-10-10', 80)"
    )
    conn.execute("INSERT INTO exam_classes (exam_id, class_id) VALUES (1, 1)")
    conn.execute("INSERT INTO exam_class_subjects (exam_id, class_subject_id, max_marks, is_active) VALUES (1, 1, 80, 1)")
    conn.commit()

    @contextmanager
    def _mock_db_cursor(database="test_db", dictionary=False, autocommit=True):
        wrapper = _ConnWrapper(conn)
        cur = wrapper.cursor(dictionary=dictionary)
        try:
            yield cur, wrapper
            if autocommit:
                wrapper.commit()
        except Exception:
            wrapper.rollback()
            raise
        finally:
            cur.close()

    monkeypatch.setattr(attendance_router, "db_cursor", _mock_db_cursor)
    monkeypatch.setattr(exams_router, "db_cursor", _mock_db_cursor)

    active_user = {"current": {"id": 1, "username": "admin@test.local", "role": "admin", "name": "Admin", "avatar": "AD"}}
    monkeypatch.setattr(main, "get_authenticated_user", lambda auth=None, cookie=None: active_user["current"])

    @contextmanager
    def _noop_lifespan(app):
        yield

    monkeypatch.setattr(main.app.router, "lifespan_context", lambda app: _noop_lifespan(app))
    conn.execute("CREATE TABLE IF NOT EXISTS school_settings(setting_key TEXT PRIMARY KEY,setting_value TEXT)")
    conn.execute("INSERT INTO school_settings(setting_key,setting_value) VALUES ('academic_year','2026-2027');")
    conn.commit()
    yield TestClient(main.app, headers={"X-Academic-Session-Revision":"0"}), active_user
    conn.close()


def test_e03_attendance_explicit_columns_and_scope(e03_env):
    client, active_user = e03_env

    # Admin sees all rows, with exact 7 columns (no created_at)
    r_adm = client.get("/attendance?date_val=2026-12-05")
    assert r_adm.status_code == 200
    rows = r_adm.json()
    assert len(rows) == 2
    assert set(rows[0].keys()) == {"attendance_id", "student_id", "student_name", "class_name", "section", "date", "status"}

    # Scoped teacher sees only Class 10 Section A
    active_user["current"] = {"id": 2, "username": "priya@test.local", "role": "teacher", "name": "Priya", "avatar": "PR"}
    r_tch = client.get("/attendance?date_val=2026-12-05")
    assert r_tch.status_code == 200
    t_rows = r_tch.json()
    assert [r["student_id"] for r in t_rows] == [101]


def test_e03_teacher_attendance_explicit_columns_and_scope(e03_env):
    client, active_user = e03_env

    # Admin sees all rows, exact 8 columns (no created_at)
    r_adm = client.get("/teacher-attendance?date_val=2026-12-05")
    assert r_adm.status_code == 200
    rows = r_adm.json()
    assert len(rows) == 2
    assert set(rows[0].keys()) == {"id", "teacher_id", "teacher_name", "post", "date", "status", "time_in", "time_out"}

    # Teacher sees only own attendance; requesting another teacher_id returns 403
    active_user["current"] = {"id": 2, "username": "priya@test.local", "role": "teacher", "name": "Priya", "avatar": "PR"}
    r_own = client.get("/teacher-attendance?date_val=2026-12-05")
    assert r_own.status_code == 200
    assert [r["teacher_id"] for r in r_own.json()] == [1]
    assert client.get("/teacher-attendance?teacher_id=2").status_code == 403


def test_e03_exam_detail_and_duplicate_explicit_columns(e03_env):
    client, active_user = e03_env

    r_det = client.get("/exams/1")
    assert r_det.status_code == 200
    detail = r_det.json()
    assert set(detail.keys()) == {
        "id", "name", "academic_year", "term", "start_date", "end_date",
        "default_max_marks", "classes", "class_subjects",
    }
    assert detail["default_max_marks"] == 80

    # Duplicate exam uses the 5 copied fields cleanly
    r_dup = client.post("/exams/1/duplicate", json={"name": "Final Term"})
    assert r_dup.status_code == 200
    new_id = r_dup.json()["id"]
    dup_det = client.get(f"/exams/{new_id}").json()
    assert dup_det["name"] == "Final Term"
    assert dup_det["academic_year"] == "2026-2027"
    assert dup_det["term"] == "Term 1"
    assert dup_det["default_max_marks"] == 80
    assert len(dup_det["classes"]) == 1
    assert len(dup_det["class_subjects"]) == 1

    # Teacher scope on exam detail preserved
    active_user["current"] = {"id": 2, "username": "priya@test.local", "role": "teacher", "name": "Priya", "avatar": "PR"}
    assert client.get("/exams/1").status_code == 200
