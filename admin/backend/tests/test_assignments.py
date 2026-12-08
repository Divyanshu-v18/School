"""Regression tests for D01 — Persistent Assignment Creation & Authorization."""

import json
import os
import re
import sqlite3
import sys
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import mysql.connector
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
import rbac  # noqa: E402
import routers.assignments as assignments_router  # noqa: E402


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


class _SQLiteCursorWrapper:
    def __init__(self, cur, dictionary=False):
        self._cur = cur
        self._dictionary = dictionary
        self.lastrowid = None
        self.rowcount = 0

    def execute(self, query, params=()):
        q = query.replace("%s", "?")
        q = re.sub(r"\s+FOR\s+(UPDATE|SHARE)\b", "", q, flags=re.IGNORECASE)
        clean_params = _normalize_sqlite_params(params)
        try:
            self._cur.execute(q, clean_params)
        except sqlite3.IntegrityError as exc:
            raise mysql.connector.IntegrityError(str(exc)) from exc
        self.lastrowid = self._cur.lastrowid
        self.rowcount = self._cur.rowcount

    def fetchone(self):
        row = self._cur.fetchone()
        if row is None:
            return None
        if self._dictionary:
            return dict(row)
        return tuple(row)

    def fetchall(self):
        rows = self._cur.fetchall()
        if self._dictionary:
            return [dict(r) for r in rows]
        return [tuple(r) for r in rows]

    def close(self):
        self._cur.close()


class _SQLiteConnWrapper:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self, dictionary=False):
        return _SQLiteCursorWrapper(self._conn.cursor(), dictionary=dictionary)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        pass


def _school_today():
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


@pytest.fixture
def env_setup(monkeypatch, tmp_path):
    db_file = tmp_path / "d01_test.sqlite"
    conn = sqlite3.connect(str(db_file), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    conn.executescript(
        """
        CREATE TABLE app_users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL,
            display_name TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1
        );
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
            class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
            section TEXT NOT NULL,
            UNIQUE (class_id, section)
        );
        CREATE TABLE teacher_details (
            teacher_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL
        );
        CREATE TABLE staff_employees (
            employee_id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            teacher_id INTEGER NULL REFERENCES teacher_details(teacher_id)
        );
        CREATE TABLE subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            normalized_name TEXT UNIQUE NOT NULL,
            code TEXT UNIQUE NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE class_subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            subject_id INTEGER NOT NULL REFERENCES subjects(id),
            teacher_id INTEGER NULL REFERENCES teacher_details(teacher_id),
            UNIQUE (class_id, subject_id)
        );
        CREATE TABLE assignments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE RESTRICT,
            section TEXT DEFAULT NULL,
            class_subject_id INTEGER NOT NULL REFERENCES class_subjects(id) ON DELETE RESTRICT,
            due_date TEXT NOT NULL,
            instructions TEXT DEFAULT NULL,
            status TEXT NOT NULL DEFAULT 'Draft',
            published_at TEXT DEFAULT NULL,
            published_by_user_id INTEGER DEFAULT NULL REFERENCES app_users(user_id) ON DELETE SET NULL,
            request_key TEXT NOT NULL UNIQUE,
            created_by_user_id INTEGER DEFAULT NULL REFERENCES app_users(user_id) ON DELETE SET NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE assignment_publication_events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            assignment_id INTEGER NOT NULL REFERENCES assignments(id) ON DELETE RESTRICT,
            event_type TEXT NOT NULL,
            previous_status TEXT NOT NULL,
            new_status TEXT NOT NULL,
            performed_by_user_id INTEGER DEFAULT NULL REFERENCES app_users(user_id) ON DELETE SET NULL,
            performed_by_name TEXT DEFAULT NULL,
            performed_at TEXT NOT NULL,
            request_key TEXT DEFAULT NULL UNIQUE
        );
        CREATE TABLE student_details (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL
        );
        CREATE TABLE student_personal_details (
            student_id INTEGER PRIMARY KEY REFERENCES student_details(student_id) ON DELETE CASCADE,
            class TEXT DEFAULT NULL,
            section TEXT DEFAULT NULL
        );
        """
    )

    # Seed users: 1=admin, 2=teacher1, 3=staff
    conn.execute("INSERT INTO app_users (user_id, username, password_hash, role, display_name) VALUES (1, 'admin@test.local', 'x', 'admin', 'Admin User')")
    conn.execute("INSERT INTO app_users (user_id, username, password_hash, role, display_name) VALUES (2, 'teacher1@test.local', 'x', 'teacher', 'Priya Sharma')")
    conn.execute("INSERT INTO app_users (user_id, username, password_hash, role, display_name) VALUES (3, 'staff1@test.local', 'x', 'staff', 'Mohan Staff')")

    # Seed classes: 1='10' (A, B), 2='9' (A, B), 3='8' (0 sections)
    conn.execute("INSERT INTO classes (id, name, display_name, sort_order) VALUES (1, '10', 'Class 10', 1)")
    conn.execute("INSERT INTO classes (id, name, display_name, sort_order) VALUES (2, '9', 'Class 9', 2)")
    conn.execute("INSERT INTO classes (id, name, display_name, sort_order) VALUES (3, '8', 'Class 8', 3)")
    conn.execute("INSERT INTO class_sections (id, class_id, section) VALUES (10, 1, 'A'), (11, 1, 'B')")
    conn.execute("INSERT INTO class_sections (id, class_id, section) VALUES (20, 2, 'A'), (21, 2, 'B')")

    # Seed teachers
    conn.execute("INSERT INTO teacher_details (teacher_id, full_name) VALUES (1, 'Priya Sharma'), (2, 'Other Teacher')")
    conn.execute("INSERT INTO staff_employees (employee_id, category, teacher_id) VALUES (1, 'teaching', 1), (2, 'teaching', 2)")

    # Seed subjects & class_subjects
    conn.execute("INSERT INTO subjects (id, name, normalized_name, code, is_active) VALUES (1, 'Mathematics', 'mathematics', 'MATH', 1)")
    conn.execute("INSERT INTO subjects (id, name, normalized_name, code, is_active) VALUES (2, 'Science', 'science', 'SCI', 1)")
    # cs 1: Class 10 Math (Priya)
    # cs 2: Class 10 Science (Other)
    # cs 3: Class 9 Math (Priya)
    # cs 4: Class 8 Math (Priya, 0 sections)
    conn.execute("INSERT INTO class_subjects (id, class_id, subject_id, teacher_id) VALUES (1, 1, 1, 1)")
    conn.execute("INSERT INTO class_subjects (id, class_id, subject_id, teacher_id) VALUES (2, 1, 2, 2)")
    conn.execute("INSERT INTO class_subjects (id, class_id, subject_id, teacher_id) VALUES (3, 2, 1, 1)")
    conn.execute("INSERT INTO class_subjects (id, class_id, subject_id, teacher_id) VALUES (4, 3, 1, 1)")

    # Teacher 1 scope: Class 10 Math ONLY Section A (1, 10); Class 9 Math BOTH A & B (3, 20), (3, 21)
    conn.execute(
        "INSERT INTO school_settings (setting_key, setting_value) VALUES (?, ?)",
        ("teacher_scope_2", json.dumps({"teacher_id": 1, "assignments": [[1, 10], [3, 20], [3, 21]]})),
    )
    conn.commit()

    lock = threading.Lock()

    @contextmanager
    def _mock_db_cursor(database="test_db", dictionary=False, autocommit=True):
        with lock:
            wrapper = _SQLiteConnWrapper(conn)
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

    monkeypatch.setattr(assignments_router, "db_cursor", _mock_db_cursor)
    monkeypatch.setattr(rbac, "teacher_scope", rbac.teacher_scope)

    active_user = {"current": {"id": 1, "username": "admin@test.local", "role": "admin", "name": "Admin User", "avatar": "AU"}}

    def _mock_auth(authorization=None, session_cookie=None):
        if active_user["current"] is None:
            from fastapi import HTTPException
            raise HTTPException(401, "Authentication required.")
        return active_user["current"]

    monkeypatch.setattr(main, "get_authenticated_user", _mock_auth)

    # Skip MySQL lifespan tasks during isolated unit/integration test
    @contextmanager
    def _noop_lifespan(app):
        yield

    monkeypatch.setattr(main.app.router, "lifespan_context", lambda app: _noop_lifespan(app))
    client = TestClient(main.app)
    yield client, conn, active_user
    conn.close()


def _as_admin(active_user):
    active_user["current"] = {"id": 1, "username": "admin@test.local", "role": "admin", "name": "Admin User", "avatar": "AU"}


def _as_teacher(active_user):
    active_user["current"] = {"id": 2, "username": "teacher1@test.local", "role": "teacher", "name": "Priya Sharma", "avatar": "PS"}


def _as_staff(active_user):
    active_user["current"] = {"id": 3, "username": "staff1@test.local", "role": "staff", "name": "Mohan Staff", "avatar": "MS"}


def _as_anon(active_user):
    active_user["current"] = None


def test_creation_persistence_and_duplicate_titles(env_setup):
    client, _, active_user = env_setup
    _as_admin(active_user)
    due = (_school_today() + timedelta(days=3)).isoformat()

    r1 = client.post(
        "/assignments",
        json={
            "title": "Chapter 1 Practice",
            "class_id": 1,
            "section": "A",
            "class_subject_id": 1,
            "due_date": due,
            "instructions": "Solve Q1-Q10",
            "request_key": "req_create_001",
        },
    )
    assert r1.status_code == 201
    a1 = r1.json()["assignment"]
    assert a1["title"] == "Chapter 1 Practice"
    assert a1["created_by_user_id"] == 1

    # Second intentional assignment with same title & due_date but different request_key
    r2 = client.post(
        "/assignments",
        json={
            "title": "Chapter 1 Practice",
            "class_id": 1,
            "section": "B",
            "class_subject_id": 1,
            "due_date": due,
            "instructions": "Solve Q1-Q10",
            "request_key": "req_create_002",
        },
    )
    assert r2.status_code == 201
    assert r2.json()["assignment"]["id"] != a1["id"]

    # Reload via GET
    g = client.get("/assignments")
    assert g.status_code == 200
    data = g.json()
    assert data["total"] == 2
    assert len(data["assignments"]) == 2


def test_validation_rules(env_setup):
    client, _, active_user = env_setup
    _as_admin(active_user)
    today = _school_today()
    future = (today + timedelta(days=2)).isoformat()
    past = (today - timedelta(days=1)).isoformat()

    # Missing title
    assert client.post("/assignments", json={"title": "   ", "class_id": 1, "class_subject_id": 1, "due_date": future, "request_key": "req_val_001"}).status_code == 422
    # Invalid class
    assert client.post("/assignments", json={"title": "Test", "class_id": 999, "class_subject_id": 1, "due_date": future, "request_key": "req_val_002"}).status_code == 404
    # Invalid section for class
    assert client.post("/assignments", json={"title": "Test", "class_id": 1, "section": "Z", "class_subject_id": 1, "due_date": future, "request_key": "req_val_003"}).status_code == 422
    # Subject not assigned to requested class (cs 3 belongs to class 2, not class 1)
    assert client.post("/assignments", json={"title": "Test", "class_id": 1, "section": "A", "class_subject_id": 3, "due_date": future, "request_key": "req_val_004"}).status_code == 422
    # Invalid due date
    assert client.post("/assignments", json={"title": "Test", "class_id": 1, "class_subject_id": 1, "due_date": "2026-02-30", "request_key": "req_val_005"}).status_code == 422
    # Past due date
    assert client.post("/assignments", json={"title": "Test", "class_id": 1, "class_subject_id": 1, "due_date": past, "request_key": "req_val_006"}).status_code == 422
    # Unsafe HTML markup
    assert client.post("/assignments", json={"title": "<script>alert(1)</script>", "class_id": 1, "class_subject_id": 1, "due_date": future, "request_key": "req_val_007"}).status_code == 422
    # Today's due date accepted
    assert client.post("/assignments", json={"title": "Due Today", "class_id": 1, "section": "A", "class_subject_id": 1, "due_date": today.isoformat(), "request_key": "req_val_008"}).status_code == 201


def test_rbac_and_teacher_scope_enforcement(env_setup):
    client, conn, active_user = env_setup
    future = (_school_today() + timedelta(days=5)).isoformat()

    # Unauthenticated rejected
    _as_anon(active_user)
    assert client.get("/assignments").status_code == 401
    assert client.post("/assignments", json={"title": "X", "class_id": 1, "class_subject_id": 1, "due_date": future, "request_key": "req_auth_001"}).status_code == 401

    # Staff rejected
    _as_staff(active_user)
    assert client.get("/assignments").status_code == 403
    assert client.post("/assignments", json={"title": "X", "class_id": 1, "class_subject_id": 1, "due_date": future, "request_key": "req_auth_002"}).status_code == 403

    # Admin creates an assignment in Class 10 Section B (teacher does NOT have B) and Class 10 Science (teacher does NOT have Science)
    _as_admin(active_user)
    assert client.post("/assignments", json={"title": "Admin 10B Math", "class_id": 1, "section": "B", "class_subject_id": 1, "due_date": future, "request_key": "req_adm_10b"}).status_code == 201
    assert client.post("/assignments", json={"title": "Admin 10 All Sec Math", "class_id": 1, "section": None, "class_subject_id": 1, "due_date": future, "request_key": "req_adm_10all"}).status_code == 201
    assert client.post("/assignments", json={"title": "Admin 10A Sci", "class_id": 1, "section": "A", "class_subject_id": 2, "due_date": future, "request_key": "req_adm_10sci"}).status_code == 201

    # Teacher tests
    _as_teacher(active_user)
    # Allowed: Class 10 Section A Math
    assert client.post("/assignments", json={"title": "Teacher 10A Math", "class_id": 1, "section": "A", "class_subject_id": 1, "due_date": future, "request_key": "req_tch_10a"}).status_code == 201
    # Forbidden: Class 10 Section B Math (partial section grant)
    assert client.post("/assignments", json={"title": "Teacher 10B Math", "class_id": 1, "section": "B", "class_subject_id": 1, "due_date": future, "request_key": "req_tch_10b"}).status_code == 403
    # Forbidden: Class 10 All Sections Math (only has A, not B)
    assert client.post("/assignments", json={"title": "Teacher 10All Math", "class_id": 1, "section": None, "class_subject_id": 1, "due_date": future, "request_key": "req_tch_10all"}).status_code == 403
    # Forbidden: Class 10 Section A Science (not teacher's subject)
    assert client.post("/assignments", json={"title": "Teacher 10A Sci", "class_id": 1, "section": "A", "class_subject_id": 2, "due_date": future, "request_key": "req_tch_sci"}).status_code == 403
    # Forbidden: Class 8 All Sections Math (class has 0 sections)
    assert client.post("/assignments", json={"title": "Teacher 8All Math", "class_id": 3, "section": None, "class_subject_id": 4, "due_date": future, "request_key": "req_tch_8all"}).status_code == 403
    # Allowed: Class 9 All Sections Math (teacher has BOTH A & B)
    assert client.post("/assignments", json={"title": "Teacher 9All Math", "class_id": 2, "section": None, "class_subject_id": 3, "due_date": future, "request_key": "req_tch_9all"}).status_code == 201

    # Teacher GET sees ONLY Teacher 10A Math and Teacher 9All Math (never 10B, 10 All, or 10A Sci)
    g = client.get("/assignments").json()
    titles = {a["title"] for a in g["assignments"]}
    assert titles == {"Teacher 10A Math", "Teacher 9All Math"}

    # If a new section 'C' is added to Class 9 without granting it to teacher, teacher immediately loses All Sections access
    conn.execute("INSERT INTO class_sections (id, class_id, section) VALUES (22, 2, 'C')")
    conn.commit()
    g_after = client.get("/assignments").json()
    assert {a["title"] for a in g_after["assignments"]} == {"Teacher 10A Math"}


def test_idempotency_and_concurrency(env_setup):
    client, conn, active_user = env_setup
    _as_admin(active_user)
    future = (_school_today() + timedelta(days=4)).isoformat()

    payload = {
        "title": "Idempotent Task",
        "class_id": 1,
        "section": "A",
        "class_subject_id": 1,
        "due_date": future,
        "instructions": "Exact instructions",
        "request_key": "req_idem_001",
    }

    # Concurrent identical requests
    responses = []

    def worker():
        responses.append(client.post("/assignments", json=payload))

    t1 = threading.Thread(target=worker)
    t2 = threading.Thread(target=worker)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert {r.status_code for r in responses} <= {200, 201}
    ids = {r.json()["assignment"]["id"] for r in responses}
    assert len(ids) == 1
    row_count = conn.execute("SELECT COUNT(*) FROM assignments WHERE request_key = 'req_idem_001'").fetchone()[0]
    assert row_count == 1

    # Reusing same request_key with different payload must return 409
    bad_payload = dict(payload, title="Tampered Title")
    r_conflict = client.post("/assignments", json=bad_payload)
    assert r_conflict.status_code == 409


def test_d02_publish_unpublish_republish_and_audit_history(env_setup):
    client, conn, active_user = env_setup
    future = (_school_today() + timedelta(days=5)).isoformat()
    past = (_school_today() - timedelta(days=1)).isoformat()

    # Admin creates a Draft assignment
    _as_admin(active_user)
    r_create = client.post(
        "/assignments",
        json={
            "title": "D02 Lifecycle Task",
            "class_id": 1,
            "section": "A",
            "class_subject_id": 1,
            "due_date": future,
            "instructions": "Complete problems 1-5",
            "request_key": "req_d02_001",
        },
    )
    assert r_create.status_code == 201
    asg = r_create.json()["assignment"]
    aid = asg["id"]
    assert asg["status"] == "Draft"
    assert asg["published_at"] is None
    assert asg["published_by_user_id"] is None

    # Unauthenticated & staff denied
    _as_anon(active_user)
    assert client.post(f"/assignments/{aid}/publish").status_code == 401
    _as_staff(active_user)
    assert client.post(f"/assignments/{aid}/publish").status_code == 403

    # Unauthorized teacher (wrong subject / wrong section) denied
    _as_teacher(active_user)
    _as_admin(active_user)
    r_other = client.post(
        "/assignments",
        json={
            "title": "Class 10B Math",
            "class_id": 1,
            "section": "B",
            "class_subject_id": 1,
            "due_date": future,
            "request_key": "req_d02_10b",
        },
    )
    other_id = r_other.json()["assignment"]["id"]
    _as_teacher(active_user)
    assert client.post(f"/assignments/{other_id}/publish").status_code == 403

    # Step 1: Admin publishes -> PUBLISH event
    _as_admin(active_user)
    r_pub1 = client.post(
        f"/assignments/{aid}/publish",
        json={"request_key": "pub_key_001", "expected_status": "Draft"},
    )
    assert r_pub1.status_code == 200
    pub1 = r_pub1.json()["assignment"]
    assert pub1["status"] == "Published"
    assert pub1["published_at"].endswith("Z")
    assert pub1["published_by_user_id"] == 1
    assert r_pub1.json()["idempotent_replay"] is False
    first_pub_at = pub1["published_at"]

    # Step 2: Authorized teacher unpublishes -> UNPUBLISH event
    _as_teacher(active_user)
    r_unpub = client.post(
        f"/assignments/{aid}/unpublish",
        json={"request_key": "unpub_key_001", "expected_status": "Published"},
    )
    assert r_unpub.status_code == 200
    unpub = r_unpub.json()["assignment"]
    assert unpub["status"] == "Draft"
    assert unpub["published_at"] is None
    assert unpub["published_by_user_id"] is None

    # Step 3: Admin republishes -> second PUBLISH event, original history preserved
    _as_admin(active_user)
    r_pub2 = client.post(
        f"/assignments/{aid}/publish",
        json={"request_key": "pub_key_002", "expected_status": "Draft"},
    )
    assert r_pub2.status_code == 200
    assert r_pub2.json()["assignment"]["status"] == "Published"

    events = conn.execute(
        "SELECT event_type, previous_status, new_status, performed_by_user_id FROM assignment_publication_events WHERE assignment_id = ? ORDER BY event_id ASC",
        (aid,),
    ).fetchall()
    assert [(e[0], e[1], e[2], e[3]) for e in events] == [
        ("PUBLISH", "Draft", "Published", 1),
        ("UNPUBLISH", "Published", "Draft", 2),
        ("PUBLISH", "Draft", "Published", 1),
    ]

    # Past-due Draft cannot be published
    conn.execute(
        "INSERT INTO assignments (title, class_id, section, class_subject_id, due_date, status, request_key, created_by_user_id) VALUES ('Past', 1, 'A', 1, ?, 'Draft', 'req_past_001', 1)",
        (past,),
    )
    conn.commit()
    past_id = conn.execute("SELECT id FROM assignments WHERE request_key = 'req_past_001'").fetchone()[0]
    assert client.post(f"/assignments/{past_id}/publish").status_code == 422

    # Status filter on GET /assignments
    assert all(a["status"] == "Published" for a in client.get("/assignments?status=Published").json()["assignments"])
    assert all(a["status"] == "Draft" for a in client.get("/assignments?status=Draft").json()["assignments"])
    assert first_pub_at is not None


def test_d02_idempotency_concurrency_and_atomicity(env_setup, monkeypatch):
    client, conn, active_user = env_setup
    _as_admin(active_user)
    future = (_school_today() + timedelta(days=5)).isoformat()

    aid = client.post(
        "/assignments",
        json={
            "title": "Concurrent Pub",
            "class_id": 1,
            "section": "A",
            "class_subject_id": 1,
            "due_date": future,
            "request_key": "req_conc_001",
        },
    ).json()["assignment"]["id"]

    # Concurrent Publish requests -> only 1 PUBLISH event
    resps = []

    def pub_worker(k):
        resps.append(client.post(f"/assignments/{aid}/publish", json={"request_key": k, "expected_status": "Draft"}))

    t1 = threading.Thread(target=pub_worker, args=("conc_pub_1",))
    t2 = threading.Thread(target=pub_worker, args=("conc_pub_2",))
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    assert {r.status_code for r in resps} == {200}
    cnt = conn.execute("SELECT COUNT(*) FROM assignment_publication_events WHERE assignment_id = ? AND event_type = 'PUBLISH'", (aid,)).fetchone()[0]
    assert cnt == 1
    winning_pub_key = conn.execute("SELECT request_key FROM assignment_publication_events WHERE assignment_id = ? AND event_type = 'PUBLISH'", (aid,)).fetchone()[0]

    # Duplicate Unpublish does not create duplicate events
    r_u1 = client.post(f"/assignments/{aid}/unpublish", json={"request_key": "conc_unpub_1"})
    r_u2 = client.post(f"/assignments/{aid}/unpublish", json={"request_key": "conc_unpub_2"})
    assert r_u1.status_code == 200 and r_u2.status_code == 200
    assert r_u2.json()["idempotent_replay"] is True
    ucnt = conn.execute("SELECT COUNT(*) FROM assignment_publication_events WHERE assignment_id = ? AND event_type = 'UNPUBLISH'", (aid,)).fetchone()[0]
    assert ucnt == 1

    # Delayed retry of the winning publish key after Unpublish must NOT re-publish
    r_late_retry = client.post(f"/assignments/{aid}/publish", json={"request_key": winning_pub_key})
    assert r_late_retry.status_code == 200
    assert r_late_retry.json()["idempotent_replay"] is True
    assert r_late_retry.json()["assignment"]["status"] == "Draft"

    # Atomicity: if audit event insert fails, status change rolls back
    def _boom(*args, **kwargs):
        raise RuntimeError("Simulated audit write failure")

    monkeypatch.setattr(assignments_router, "_record_publication_event", _boom)
    r_fail = client.post(f"/assignments/{aid}/publish", json={"request_key": "fail_pub_001"})
    assert r_fail.status_code == 500
    row_status = conn.execute("SELECT status, published_at FROM assignments WHERE id = ?", (aid,)).fetchone()
    assert row_status[0] == "Draft" and row_status[1] is None


def test_d02_student_delivery_helper(env_setup):
    client, conn, active_user = env_setup
    _as_admin(active_user)
    future = (_school_today() + timedelta(days=5)).isoformat()

    # Seed students: 101 in Class 10 A, 102 in Class 10 B, 103 in Class 9 A
    conn.execute("INSERT INTO student_details (student_id, full_name) VALUES (101, 'Aarav'), (102, 'Diya'), (103, 'Kabir')")
    conn.execute("INSERT INTO student_personal_details (student_id, class, section) VALUES (101, '10', 'A'), (102, '10', 'B'), (103, '9', 'A')")
    conn.commit()

    # Create 4 assignments: 10A Published, 10 All Sections Published, 10A Draft, 9A Published
    a_10a_pub = client.post("/assignments", json={"title": "10A Pub", "class_id": 1, "section": "A", "class_subject_id": 1, "due_date": future, "request_key": "sd_key_001"}).json()["assignment"]["id"]
    a_10all_pub = client.post("/assignments", json={"title": "10All Pub", "class_id": 1, "section": None, "class_subject_id": 1, "due_date": future, "request_key": "sd_key_002"}).json()["assignment"]["id"]
    client.post("/assignments", json={"title": "10A Draft", "class_id": 1, "section": "A", "class_subject_id": 1, "due_date": future, "request_key": "sd_key_003"})
    a_9a_pub = client.post("/assignments", json={"title": "9A Pub", "class_id": 2, "section": "A", "class_subject_id": 3, "due_date": future, "request_key": "sd_key_004"}).json()["assignment"]["id"]

    client.post(f"/assignments/{a_10a_pub}/publish")
    client.post(f"/assignments/{a_10all_pub}/publish")
    client.post(f"/assignments/{a_9a_pub}/publish")

    with assignments_router.db_cursor(dictionary=True) as (cur, _):
        s101 = {a["title"] for a in assignments_router.get_published_assignments_for_student(cur, 101)}
        s102 = {a["title"] for a in assignments_router.get_published_assignments_for_student(cur, 102)}
        s103 = {a["title"] for a in assignments_router.get_published_assignments_for_student(cur, 103)}
        unknown = assignments_router.get_published_assignments_for_student(cur, 99999)

    assert s101 == {"10A Pub", "10All Pub"}
    assert s102 == {"10All Pub"}
    assert s103 == {"9A Pub"}
    assert unknown == []

    # Transfer student 101 from 10 A to 10 B -> dynamically loses 10A Pub
    conn.execute("UPDATE student_personal_details SET section = 'B' WHERE student_id = 101")
    conn.commit()
    with assignments_router.db_cursor(dictionary=True) as (cur, _):
        s101_moved = {a["title"] for a in assignments_router.get_published_assignments_for_student(cur, 101)}
    assert s101_moved == {"10All Pub"}

