"""
Integration and smoke tests for the two-table Subjects refactor.
Uses an in-memory SQLite database to simulate MySQL/TiDB tables and transactions
without touching live production data.
"""

import re
import sqlite3
import sys
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

from starlette.requests import Request

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import rbac  # noqa: E402
import routers.exams as exams_router  # noqa: E402
import routers.subjects as subjects_router  # noqa: E402
from main import app  # noqa: E402


admin_request = Request({"type": "http", "headers":[(b"x-academic-session-revision",b"0")], "state": {"user": {"id": 1, "role": "admin"}}})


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
    """Translates MySQL %s placeholders and row dicts for sqlite3."""

    def __init__(self, conn: sqlite3.Connection, dictionary: bool = False):
        self._conn = conn
        self._cur = conn.cursor()
        self._dictionary = dictionary
        self.lastrowid = None
        self.rowcount = 0

    def execute(self, sql: str, params=()):
        q = sql.replace("%s", "?").replace(" FOR UPDATE", "")

        # Translate the MySQL exam-results upsert into SQLite syntax.
        if (
            re.search(r"\bINSERT\s+INTO\s+results\b", q, re.IGNORECASE)
            and re.search(r"\bON\s+DUPLICATE\s+KEY\s+UPDATE\b", q, re.IGNORECASE)
        ):
            q = re.sub(
                r"ON\s+DUPLICATE\s+KEY\s+UPDATE\s+"
                r"marks_obtained\s*=\s*VALUES\(marks_obtained\)\s*,\s*"
                r"max_marks\s*=\s*VALUES\(max_marks\)",
                """
                ON CONFLICT(exam_id, student_id, class_subject_id)
                DO UPDATE SET
                    marks_obtained = excluded.marks_obtained,
                    max_marks = excluded.max_marks
                """,
                q,
                count=1,
                flags=re.IGNORECASE,
            )

        self._cur.execute(q, _normalize_sqlite_params(params))
        self.lastrowid = self._cur.lastrowid
        self.rowcount = self._cur.rowcount

    def _to_row(self, row):
        if row is None:
            return None
        if self._dictionary:
            cols = [d[0] for d in self._cur.description]
            return dict(zip(cols, row))
        return tuple(row)

    def fetchone(self):
        return self._to_row(self._cur.fetchone())

    def fetchall(self):
        rows = self._cur.fetchall()
        if self._dictionary:
            cols = [d[0] for d in self._cur.description]
            return [dict(zip(cols, r)) for r in rows]
        return [tuple(r) for r in rows]


@pytest.fixture()
def test_db(monkeypatch):
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(
        """
        CREATE TABLE classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            display_name TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        );
        INSERT INTO classes (id, name, display_name, sort_order) VALUES
            (1, '8', 'Class 8', 12),
            (2, '9', 'Class 9', 13),
            (3, '10', 'Class 10', 14),
            (4, '11', 'Class 11', 15),
            (5, '12', 'Class 12', 16);

        CREATE TABLE teacher_details (
            teacher_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL
        );
        INSERT INTO teacher_details (teacher_id, full_name) VALUES (1, 'Rahul Sharma');

        CREATE TABLE staff_employees (teacher_id INTEGER UNIQUE, category TEXT);
        INSERT INTO staff_employees VALUES (1,'teaching');
        CREATE TABLE school_settings(setting_key TEXT PRIMARY KEY, setting_value TEXT);
        INSERT INTO school_settings(setting_key,setting_value) VALUES ('academic_year','2026-2027');
        CREATE TABLE subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            normalized_name TEXT NOT NULL UNIQUE,
            code TEXT NOT NULL UNIQUE,
            description TEXT,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE class_subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE RESTRICT,
            subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE RESTRICT,
            teacher_id INTEGER REFERENCES teacher_details(teacher_id) ON DELETE SET NULL,
            periods_per_week INTEGER,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(class_id, subject_id)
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
            exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
            class_id INTEGER NOT NULL REFERENCES classes(id) ON DELETE RESTRICT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(exam_id, class_id)
        );

        CREATE TABLE exam_class_subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
            class_subject_id INTEGER NOT NULL REFERENCES class_subjects(id) ON DELETE RESTRICT,
            max_marks INTEGER,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(exam_id, class_subject_id)
        );

        CREATE TABLE student_details (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL
        );
        INSERT INTO student_details (student_id, full_name) VALUES
            (101, 'Aarav Verma'),
            (102, 'Diya Nair');

        CREATE TABLE student_personal_details (
            student_id INTEGER PRIMARY KEY,
            admission_no TEXT,
            class TEXT NOT NULL,
            section TEXT
        );
        INSERT INTO student_personal_details (student_id, admission_no, class, section) VALUES
            (101, 'ADM-101', '10', 'A'),
            (102, 'ADM-102', '10', 'A');

        CREATE TABLE results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
            student_id INTEGER NOT NULL,
            class_subject_id INTEGER NOT NULL REFERENCES class_subjects(id) ON DELETE RESTRICT,
            marks_obtained INTEGER NOT NULL,
            max_marks INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(exam_id, student_id, class_subject_id)
        );
        """
    )

    @contextmanager
    def _mock_db_cursor(database="school_management", dictionary=False, autocommit=True):
        cur = _SQLiteCursorWrapper(conn, dictionary=dictionary)
        try:
            yield cur, conn
            if autocommit:
                conn.commit()
        except Exception:
            conn.rollback()
            raise

    monkeypatch.setattr(subjects_router, "db_cursor", _mock_db_cursor)
    monkeypatch.setattr(exams_router, "db_cursor", _mock_db_cursor)
    yield conn
    conn.close()


@pytest.fixture()
def admin_client(test_db):
    # Bypass auth middleware by setting request.state or patching session lookup
    # Easier: call router endpoints directly or patch security.validate_session
    return TestClient(app)


def test_rbac_permissions():
    assert rbac.is_allowed("teacher", "GET", "/subjects") is True
    assert rbac.is_allowed("teacher", "GET", "/classes") is True
    assert rbac.is_allowed("teacher", "GET", "/classes/3/subjects") is True
    assert rbac.is_allowed("teacher", "POST", "/subjects") is False
    assert rbac.is_allowed("teacher", "PUT", "/subjects/1") is False
    assert rbac.is_allowed("teacher", "DELETE", "/subjects/1") is False
    assert rbac.is_allowed("teacher", "POST", "/class-subjects") is False
    assert rbac.is_allowed("teacher", "POST", "/class-subjects/copy") is False
    assert rbac.is_allowed("admin", "POST", "/subjects") is True
    assert rbac.is_allowed("admin", "DELETE", "/class-subjects/1") is True


def test_marks_require_class_membership_before_any_write(test_db):
    from fastapi import HTTPException
    from models.exam import ExamCreate, ResultBatchUpsert
    from models.subject import SubjectCreate, SubjectClassAssignment

    subjects_router.create_subject(SubjectCreate(
        name="Art", assignments=[SubjectClassAssignment(class_id=3)]
    ))
    cs = subjects_router.get_class_subjects(3, request=admin_request)[0]["id"]
    exam = exams_router.create_exam(ExamCreate(name="QA", class_ids=[3], default_max_marks=40), request=admin_request)["id"]
    test_db.execute("UPDATE student_personal_details SET class='9' WHERE student_id=102")
    test_db.commit()
    for sid in (102, 999):
        with pytest.raises(HTTPException) as err:
            exams_router.upsert_exam_results_batch(exam, ResultBatchUpsert(
                class_subject_id=cs, entries=[dict(student_id=101, marks_obtained=17),
                                              dict(student_id=sid, marks_obtained=18)]
            ), request=admin_request)
        assert err.value.status_code == 400
        assert test_db.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 0
    exams_router.upsert_exam_results_batch(exam, ResultBatchUpsert(
        class_subject_id=cs, entries=[dict(student_id=101, marks_obtained=17)]
    ), request=admin_request)
    report = exams_router.get_student_exam_report(exam, 101, request=admin_request)
    assert (report["total_obtained"], report["total_max_marks"], report["percentage"]) == (17, 40, 42.5)


def test_subjects_lifecycle_and_exams_integration(test_db):
    from models.exam import (
        ExamAddClasses,
        ExamClassSubjectUpdate,
        ExamCreate,
        ExamDuplicate,
        ResultBatchUpsert,
        ResultEntryItem,
    )
    from models.subject import (
        ClassSubjectBatchAssign,
        ClassSubjectCopy,
        ClassSubjectUpdate,
        SubjectCreate,
        SubjectUpdate,
    )
    from fastapi import HTTPException

    # 1. Create Mathematics once -> code MATH
    res = subjects_router.create_subject(SubjectCreate(name="  Mathematics  ", description="Core math"))
    assert res["code"] == "MATH"
    math_id = res["id"]

    # Duplicate normalized name -> 409
    with pytest.raises(HTTPException) as exc:
        subjects_router.create_subject(SubjectCreate(name="mathematics"))
    assert exc.value.status_code == 409

    # Code collision -> MATH2
    res2 = subjects_router.create_subject(SubjectCreate(name="Mathematical Logic"))
    assert res2["code"] == "MATH2"

    # 2. Assign Mathematics to Classes 8-12 in one action
    assign_res = subjects_router.assign_subject_to_classes(
        ClassSubjectBatchAssign(subject_id=math_id, class_ids=[1, 2, 3, 4, 5], teacher_id=1, periods_per_week=6)
    )
    assert len(assign_res["created"]) == 5
    assert len(assign_res["skipped"]) == 0

    # Re-run same assignment -> all 5 skipped
    assign_again = subjects_router.assign_subject_to_classes(
        ClassSubjectBatchAssign(subject_id=math_id, class_ids=[1, 2, 3, 4, 5])
    )
    assert len(assign_again["created"]) == 0
    assert len(assign_again["skipped"]) == 5

    # 3. Rename Mathematics -> Advanced Mathematics; verify Class 10 (id=3) reflects it
    subjects_router.update_subject(math_id, SubjectUpdate(name="Advanced Mathematics", description="Updated"))
    cls10_subs = subjects_router.get_class_subjects(3, request=admin_request)
    assert len(cls10_subs) == 1
    assert cls10_subs[0]["subject_name"] == "Advanced Mathematics"
    assert cls10_subs[0]["teacher_name"] == "Rahul Sharma"
    assert cls10_subs[0]["periods_per_week"] == 6
    cs10_id = cls10_subs[0]["id"]

    # 4. Deleting an assigned subject is blocked with 409
    with pytest.raises(HTTPException) as del_exc:
        subjects_router.delete_subject(math_id)
    assert del_exc.value.status_code == 409

    # 5. Update class-subject teacher/periods
    subjects_router.update_class_subject(cs10_id, ClassSubjectUpdate(teacher_id=None, periods_per_week=5, notes="Board focus"))
    cls10_subs = subjects_router.get_class_subjects(3, request=admin_request)
    assert cls10_subs[0]["periods_per_week"] == 5
    assert cls10_subs[0]["teacher_name"] is None

    # 6. Create an exam for Classes 9 (id=2) and 10 (id=3) -> auto-creates exam_class_subjects
    exam_res = exams_router.create_exam(
        ExamCreate(
            name="Mid Term",
            academic_year="2026-27",
            term="Term 1",
            start_date="2026-10-15",
            end_date="2026-10-25",
            default_max_marks=100,
            class_ids=[2, 3],
        )
    , request=admin_request)
    exam_id = exam_res["id"]
    assert exam_res["classes_count"] == 2
    assert exam_res["subjects_count"] == 2

    all_exams = exams_router.get_exams(class_id=3, request=admin_request)
    assert len(all_exams) == 1
    assert all_exams[0]["name"] == "Mid Term"

    ecs_rows = exams_router.get_exam_class_subjects(exam_id, request=admin_request)
    assert len(ecs_rows) == 2
    ecs10 = next(r for r in ecs_rows if r["class_id"] == 3)
    assert ecs10["effective_max_marks"] == 100
    assert ecs10["subject_name"] == "Advanced Mathematics"

    # Override max_marks on one exam_class_subject and enter batch results
    exams_router.update_exam_class_subject(ecs10["id"], ExamClassSubjectUpdate(max_marks=80, is_active=True), request=admin_request)

    sheet = exams_router.get_exam_result_sheet(exam_id, class_id=3, class_subject_id=cs10_id, request=admin_request)
    assert sheet["max_marks"] == 80
    assert len(sheet["students"]) == 2

    # Marks exceeding max_marks -> 400
    with pytest.raises(HTTPException) as over_exc:
        exams_router.upsert_exam_results_batch(
            exam_id,
            ResultBatchUpsert(
                class_subject_id=cs10_id,
                entries=[ResultEntryItem(student_id=101, marks_obtained=85)],
            ),
            request=admin_request,
        )
    assert over_exc.value.status_code == 400

    batch_res = exams_router.upsert_exam_results_batch(
        exam_id,
        ResultBatchUpsert(
            class_subject_id=cs10_id,
            entries=[
                ResultEntryItem(student_id=101, marks_obtained=74),
                ResultEntryItem(student_id=102, marks_obtained=60),
            ],
        ),
        request=admin_request,
    )
    assert batch_res["saved_count"] == 2
    assert batch_res["max_marks"] == 80

    # Upsert existing mark
    exams_router.upsert_exam_results_batch(
        exam_id,
        ResultBatchUpsert(
            class_subject_id=cs10_id,
            entries=[ResultEntryItem(student_id=101, marks_obtained=76)],
        ),
        request=admin_request,
    )

    results = exams_router.get_exam_results(exam_id, class_subject_id=cs10_id, request=admin_request)
    assert len(results) == 2
    assert results[0]["marks_obtained"] == 76
    assert results[0]["max_marks"] == 80

    report = exams_router.get_student_exam_report(exam_id, 101, request=admin_request)
    assert report["total_obtained"] == 76
    assert report["total_max_marks"] == 80
    assert report["percentage"] == 95.0

    student_marks = exams_router.get_student_marks(101, request=admin_request)
    assert len(student_marks) == 1
    assert student_marks[0]["subject"] == "Advanced Mathematics"
    assert student_marks[0]["max_marks"] == 80

    # 6b. Untick one subject (is_active=False) -> blocked for result entry; add Class 8 (id=1) later
    ecs9 = next(r for r in ecs_rows if r["class_id"] == 2)
    exams_router.update_exam_class_subject(ecs9["id"], ExamClassSubjectUpdate(max_marks=None, is_active=False), request=admin_request)
    with pytest.raises(HTTPException) as inactive_exc:
        exams_router.get_exam_result_sheet(exam_id, class_id=2, class_subject_id=ecs9["class_subject_id"], request=admin_request)
    assert inactive_exc.value.status_code == 400
    add_cls_res = exams_router.add_exam_classes(exam_id, ExamAddClasses(class_ids=[1]), request=admin_request)
    assert add_cls_res["added_classes"] == 1
    assert add_cls_res["subjects_created"] == 1

    # 6c. Duplicate exam -> copies exam, classes, and subject settings (max_marks & is_active)
    dup_res = exams_router.duplicate_exam(exam_id, ExamDuplicate(name="Final Term"), request=admin_request)
    dup_id = dup_res["id"]
    assert dup_res["name"] == "Final Term"
    assert dup_res["classes_count"] == 3
    assert dup_res["subjects_count"] == 3

    dup_detail = exams_router.get_exam_detail(dup_id, request=admin_request)
    assert dup_detail["name"] == "Final Term"
    assert len(dup_detail["classes"]) == 3
    dup_by_cls = {r["class_id"]: r for r in dup_detail["class_subjects"]}
    assert dup_by_cls[3]["max_marks"] == 80
    assert bool(dup_by_cls[3]["is_active"]) is True
    assert bool(dup_by_cls[2]["is_active"]) is False
    assert dup_by_cls[1]["max_marks"] is None

    # 7. Remove from one unexamined class (Class 12, id=5) -> subject remains
    cls12_subs = subjects_router.get_class_subjects(5, request=admin_request)
    subjects_router.delete_class_subject(cls12_subs[0]["id"])
    assert len(subjects_router.get_class_subjects(5, request=admin_request)) == 0
    all_subs = subjects_router.get_subjects(request=admin_request)
    math_row = next(s for s in all_subs if s["id"] == math_id)
    assert math_row["assigned_classes_count"] == 4

    # 8. Copy from Class 10 to Class 12 -> copies Advanced Mathematics
    copy_res = subjects_router.copy_class_subjects(ClassSubjectCopy(source_class_id=3, target_class_ids=[5]))
    assert len(copy_res["created"]) == 1
    assert len(subjects_router.get_class_subjects(5, request=admin_request)) == 1


def test_app_routes_smoke():
    paths = set(app.openapi()["paths"].keys())
    expected = {
        "/subjects",
        "/subjects/{subject_id}",
        "/classes",
        "/classes/{class_id}/subjects",
        "/class-subjects",
        "/class-subjects/{assignment_id}",
        "/class-subjects/copy",
        "/exams",
        "/exams/{exam_id}",
        "/exams/{exam_id}/classes",
        "/exams/{exam_id}/duplicate",
        "/exams/{exam_id}/class-subjects",
        "/exams/{exam_id}/result-sheet",
        "/exams/{exam_id}/results/batch",
        "/exams/{exam_id}/students/{student_id}/report",
        "/exam-class-subjects/{ecs_id}",
        "/students",
        "/teachers",
        "/attendance",
        "/timetable",
        "/admin/dashboard-stats",
    }
    missing = expected - paths
    assert not missing, f"Missing expected routes: {missing}"


def test_create_and_edit_subject_with_class_teacher_assignments(test_db):
    from fastapi import HTTPException
    from models.subject import SubjectClassAssignment, SubjectCreate, SubjectUpdate

    # Add a second teacher to test per-class teacher selection
    test_db.execute("INSERT INTO teacher_details (teacher_id, full_name) VALUES (2, 'Neha Gupta')")
    test_db.execute("INSERT INTO staff_employees VALUES (2,'teaching')")
    test_db.commit()

    # 1. Create subject with one class and one teacher
    res1 = subjects_router.create_subject(
        SubjectCreate(
            name="Physics",
            description="Mechanics & Optics",
            assignments=[SubjectClassAssignment(class_id=3, teacher_id=1)],
        )
    )
    phy_id = res1["id"]
    assert res1["assigned_count"] == 1
    cls10 = subjects_router.get_class_subjects(3, request=admin_request)
    assert len(cls10) == 1
    assert cls10[0]["subject_name"] == "Physics"
    assert cls10[0]["teacher_id"] == 1
    assert cls10[0]["teacher_name"] == "Rahul Sharma"

    # 2. Create subject with multiple classes: different teachers + one without teacher
    res2 = subjects_router.create_subject(
        SubjectCreate(
            name="Chemistry",
            assignments=[
                SubjectClassAssignment(class_id=1, teacher_id=1),
                SubjectClassAssignment(class_id=2, teacher_id=2),
                SubjectClassAssignment(class_id=3, teacher_id=None),
            ],
        )
    )
    chem_id = res2["id"]
    assert res2["assigned_count"] == 3
    all_subs = subjects_router.get_subjects(request=admin_request)
    chem_row = next(s for s in all_subs if s["id"] == chem_id)
    assert chem_row["assigned_classes_count"] == 3
    by_cid = {c["class_id"]: c for c in chem_row["assigned_classes"]}
    assert by_cid[1]["teacher_id"] == 1
    assert by_cid[2]["teacher_id"] == 2
    assert by_cid[3]["teacher_id"] is None

    # 3. Create subject without assigning any class or teacher
    res3 = subjects_router.create_subject(SubjectCreate(name="Biology"))
    assert res3["assigned_count"] == 0

    # 4. Edit existing subject: add Class 4 with teacher 2, change Class 1 to teacher 2, remove Class 3
    subjects_router.update_subject(
        chem_id,
        SubjectUpdate(
            name="Chemistry",
            description="Updated Chem",
            assignments=[
                SubjectClassAssignment(class_id=1, teacher_id=2),
                SubjectClassAssignment(class_id=2, teacher_id=2),
                SubjectClassAssignment(class_id=4, teacher_id=1),
            ],
        ),
    )
    all_subs_after = subjects_router.get_subjects(request=admin_request)
    chem_after = next(s for s in all_subs_after if s["id"] == chem_id)
    assert chem_after["assigned_classes_count"] == 3
    by_cid_after = {c["class_id"]: c for c in chem_after["assigned_classes"]}
    assert set(by_cid_after.keys()) == {1, 2, 4}
    assert by_cid_after[1]["teacher_id"] == 2
    assert by_cid_after[4]["teacher_id"] == 1

    # Existing Physics subject must be unaffected
    phy_after = next(s for s in all_subs_after if s["id"] == phy_id)
    assert phy_after["assigned_classes_count"] == 1
    assert phy_after["assigned_classes"][0]["teacher_id"] == 1

    # 5. Transaction rollback on invalid class_id -> subject is NOT created
    with pytest.raises(HTTPException) as bad_cls:
        subjects_router.create_subject(
            SubjectCreate(
                name="History",
                assignments=[SubjectClassAssignment(class_id=999, teacher_id=1)],
            )
        )
    assert bad_cls.value.status_code == 404
    assert not any(s["name"] == "History" for s in subjects_router.get_subjects(request=admin_request))

    # 6. Transaction rollback on invalid teacher_id -> subject is NOT created
    with pytest.raises(HTTPException) as bad_tch:
        subjects_router.create_subject(
            SubjectCreate(
                name="Geography",
                assignments=[SubjectClassAssignment(class_id=1, teacher_id=999)],
            )
        )
    assert bad_tch.value.status_code == 404
    assert not any(s["name"] == "Geography" for s in subjects_router.get_subjects(request=admin_request))


def test_subject_rename_preserves_scored_exam_assignment(test_db):
    from models.exam import ExamCreate, ResultBatchUpsert
    from models.subject import SubjectClassAssignment, SubjectCreate, SubjectUpdate

    subject = subjects_router.create_subject(SubjectCreate(
        name="Physics", assignments=[SubjectClassAssignment(class_id=3, teacher_id=1)]
    ))
    assignment_id = subjects_router.get_class_subjects(3, request=admin_request)[0]["id"]
    exam_id = exams_router.create_exam(ExamCreate(name="Term", class_ids=[3]), request=admin_request)["id"]
    exams_router.upsert_exam_results_batch(exam_id, ResultBatchUpsert(
        class_subject_id=assignment_id, entries=[{"student_id": 101, "marks_obtained": 72}]
    ), request=admin_request)

    subjects_router.update_subject(subject["id"], SubjectUpdate(name="Applied Physics"))

    assignment, = subjects_router.get_class_subjects(3, request=admin_request)
    assert (assignment["id"], assignment["teacher_id"]) == (assignment_id, 1)
    report = exams_router.get_student_exam_report(exam_id, 101, request=admin_request)
    mark, = report["subjects"]
    assert (mark["subject_name"], mark["class_subject_id"], mark["marks_obtained"]) == (
        "Applied Physics", assignment_id, 72
    )
