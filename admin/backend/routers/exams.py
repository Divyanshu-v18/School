"""
Exams, exam classes, exam class-subjects, and exam results router.
An exam is a term/label that participating classes and their class_subjects attach to.
"""

import logging
from typing import List, Optional

from rbac import teacher_scope
from fastapi import Request, APIRouter, HTTPException

from services.academic_session import canonical, checked_year
from database import db_cursor
from models.exam import (
    ExamAddClasses,
    ExamClassSubjectUpdate,
    ExamCreate,
    ExamDuplicate,
    ExamUpdate,
    ResultBatchUpsert,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Exams"])


def _validate_exam_fields(
    name: str,
    default_max_marks: int,
    start_date,
    end_date,
) -> str:
    clean_name = " ".join(name.strip().split())
    if not clean_name:
        raise HTTPException(status_code=400, detail="Exam name is required.")
    if default_max_marks <= 0:
        raise HTTPException(status_code=400, detail="Default max marks must be a positive number.")
    if start_date and end_date and end_date < start_date:
        raise HTTPException(status_code=400, detail="End date cannot be earlier than start date.")
    return clean_name


def _validate_class_ids(cur, class_ids: List[int]) -> List[int]:
    unique_ids = list(dict.fromkeys(class_ids))
    if not unique_ids:
        raise HTTPException(status_code=400, detail="Select at least one class for the exam.")
    placeholders = ", ".join(["%s"] * len(unique_ids))
    cur.execute(f"SELECT id FROM classes WHERE id IN ({placeholders})", tuple(unique_ids))
    found = {r["id"] for r in cur.fetchall()}
    if len(found) != len(unique_ids):
        raise HTTPException(status_code=404, detail="One or more selected classes were not found.")
    return unique_ids


def _populate_exam_class_subjects(cur, exam_id: int, class_ids: List[int]) -> int:
    """Create exam_class_subjects rows for every class_subject belonging to `class_ids`."""
    if not class_ids:
        return 0
    placeholders = ", ".join(["%s"] * len(class_ids))
    cur.execute(
        f"SELECT id FROM class_subjects WHERE class_id IN ({placeholders})",
        tuple(class_ids),
    )
    cs_ids = [r["id"] for r in cur.fetchall()]
    if not cs_ids:
        return 0

    cur.execute(
        "SELECT class_subject_id FROM exam_class_subjects WHERE exam_id = %s",
        (exam_id,),
    )
    existing = {r["class_subject_id"] for r in cur.fetchall()}

    created = 0
    for cs_id in cs_ids:
        if cs_id in existing:
            continue
        cur.execute(
            """
            INSERT INTO exam_class_subjects (exam_id, class_subject_id, max_marks, is_active)
            VALUES (%s, %s, NULL, TRUE)
            """,
            (exam_id, cs_id),
        )
        existing.add(cs_id)
        created += 1
    return created


def _teacher_exam_classes(cur, scope, exam_id=None):
    """Map accessible exams to classes and active assigned subject counts."""
    subjects = sorted({sid for sid, _, _ in scope.groups})
    if not subjects:
        return {}
    placeholders = ", ".join(["%s"] * len(subjects))
    sql = f"""SELECT ecs.exam_id, cs.class_id, COUNT(*) AS subjects_count
              FROM exam_class_subjects ecs JOIN class_subjects cs ON cs.id=ecs.class_subject_id
              JOIN exam_classes ec ON ec.exam_id=ecs.exam_id AND ec.class_id=cs.class_id
              WHERE ecs.is_active AND cs.id IN ({placeholders})"""
    if exam_id is not None:
        sql += " AND ecs.exam_id=%s"
        subjects.append(exam_id)
    cur.execute(sql + " GROUP BY ecs.exam_id, cs.class_id", tuple(subjects))
    exams = {}
    for row in cur.fetchall():
        exams.setdefault(row["exam_id"], {})[row["class_id"]] = row["subjects_count"]
    return exams


def _require_exam(cur, scope, exam_id):
    classes = _teacher_exam_classes(cur, scope, exam_id).get(exam_id)
    if not classes:
        raise HTTPException(403, "Exam outside teaching assignments.")
    return classes


def _admin_exam_year(cur, request, exam_id=None, *, writing=False, supplied=None):
    if request.state.user["role"] == "teacher":
        return None
    active = checked_year(cur, request=request, writing=writing)
    def matches(value):
        try:
            return canonical(value) == active
        except ValueError:
            return False
    if supplied is not None and not matches(supplied):
        raise HTTPException(409, {"code": "academic_session_conflict"})
    if exam_id is not None:
        cur.execute("SELECT academic_year FROM exams WHERE id=%s", (exam_id,))
        row = cur.fetchone()
        if row is None:
            raise HTTPException(404, "Exam not found.")
        if not matches(row["academic_year"]):
            raise HTTPException(409, {"code": "academic_session_conflict"})
    return active


@router.get("/exams")
def get_exams(request: Request, class_id: Optional[int] = None, search: Optional[str] = None):
    """Retrieve all exams with participating classes and subject counts."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            active = _admin_exam_year(cur, request)
            conditions = []
            params = []
            if active:
                conditions.append("e.academic_year IN (%s,%s)")
                params.extend((active, active[:5]+active[-2:]))

            if class_id is not None:
                conditions.append(
                    "EXISTS (SELECT 1 FROM exam_classes ec_f WHERE ec_f.exam_id = e.id AND ec_f.class_id = %s)"
                )
                params.append(class_id)

            if search and search.strip():
                term = f"%{search.strip()}%"
                conditions.append("(e.name LIKE %s OR e.term LIKE %s OR e.academic_year LIKE %s)")
                params.extend([term, term, term])

            where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

            cur.execute(
                f"""
                SELECT
                    e.id,
                    e.name,
                    e.academic_year,
                    e.term,
                    e.start_date,
                    e.end_date,
                    e.default_max_marks,
                    e.created_at,
                    e.updated_at,
                    COUNT(DISTINCT ec.class_id) AS classes_count,
                    COUNT(DISTINCT CASE WHEN ecs.is_active THEN ecs.id END) AS subjects_count
                FROM exams e
                LEFT JOIN exam_classes ec ON ec.exam_id = e.id
                LEFT JOIN exam_class_subjects ecs ON ecs.exam_id = e.id
                {where_clause}
                GROUP BY e.id
                ORDER BY COALESCE(e.start_date, e.created_at) DESC, e.id DESC
                """,
                tuple(params),
            )
            exams = cur.fetchall()

            if exams:
                exam_ids = [e["id"] for e in exams]
                placeholders = ", ".join(["%s"] * len(exam_ids))
                cur.execute(
                    f"""
                    SELECT
                        ec.exam_id,
                        c.id AS class_id,
                        c.name,
                        c.display_name
                    FROM exam_classes ec
                    INNER JOIN classes c ON ec.class_id = c.id
                    WHERE ec.exam_id IN ({placeholders})
                    ORDER BY c.sort_order ASC, c.id ASC
                    """,
                    tuple(exam_ids),
                )
                by_exam = {}
                for row in cur.fetchall():
                    by_exam.setdefault(row["exam_id"], []).append(
                        {
                            "class_id": row["class_id"],
                            "name": row["name"],
                            "display_name": row["display_name"],
                        }
                    )
                for ex in exams:
                    ex["classes"] = by_exam.get(ex["id"], [])

            scope = teacher_scope(request, cur)
            if scope:
                allowed = _teacher_exam_classes(cur, scope)
                visible = []
                for exam in exams:
                    classes = allowed.get(exam["id"], {})
                    if classes and (class_id is None or class_id in classes):
                        exam["classes"] = [c for c in exam["classes"] if c["class_id"] in classes]
                        exam.update(classes_count=len(classes), subjects_count=sum(classes.values()))
                        visible.append(exam)
                return visible
            return exams
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to load exams")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.get("/exams/{exam_id}")
def get_exam_detail(exam_id: int, request: Request):
    """Retrieve a single exam with its participating classes and exam_class_subjects."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            _admin_exam_year(cur, request, exam_id)
            cur.execute(
                """
                SELECT id, name, academic_year, term, start_date, end_date, default_max_marks
                FROM exams
                WHERE id = %s
                """,
                (exam_id,),
            )
            exam = cur.fetchone()
            if not exam:
                raise HTTPException(status_code=404, detail="Exam not found.")

            cur.execute(
                """
                SELECT c.id AS class_id, c.name, c.display_name
                FROM exam_classes ec
                INNER JOIN classes c ON ec.class_id = c.id
                WHERE ec.exam_id = %s
                ORDER BY c.sort_order ASC, c.id ASC
                """,
                (exam_id,),
            )
            exam["classes"] = cur.fetchall()

            cur.execute(
                """
                SELECT
                    ecs.id,
                    ecs.exam_id,
                    ecs.class_subject_id,
                    ecs.max_marks,
                    COALESCE(ecs.max_marks, e.default_max_marks) AS effective_max_marks,
                    ecs.is_active,
                    c.id AS class_id,
                    c.name AS class_name,
                    c.display_name AS class_display_name,
                    s.id AS subject_id,
                    s.name AS subject_name,
                    s.code AS subject_code
                FROM exam_class_subjects ecs
                INNER JOIN exams e ON ecs.exam_id = e.id
                INNER JOIN class_subjects cs ON ecs.class_subject_id = cs.id
                INNER JOIN classes c ON cs.class_id = c.id
                INNER JOIN subjects s ON cs.subject_id = s.id
                WHERE ecs.exam_id = %s
                ORDER BY c.sort_order ASC, c.id ASC, s.name ASC
                """,
                (exam_id,),
            )
            exam["class_subjects"] = cur.fetchall()
            scope = teacher_scope(request, cur)
            if scope:
                classes = _require_exam(cur, scope, exam_id)
                ids = {sid for sid, _, _ in scope.groups}
                exam["classes"] = [c for c in exam["classes"] if c["class_id"] in classes]
                exam["class_subjects"] = [s for s in exam["class_subjects"] if s["class_id"] in classes and s["class_subject_id"] in ids and s["is_active"]]
            return exam
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to load exam %s", exam_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.get("/exams/{exam_id}/class-subjects")
def get_exam_class_subjects(
    exam_id: int,
    request: Request,
    class_id: Optional[int] = None,
    include_inactive: bool = False,
):
    """List exam_class_subjects for an exam, optionally filtered by class_id."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            _admin_exam_year(cur, request, exam_id)
            cur.execute("SELECT id FROM exams WHERE id = %s", (exam_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Exam not found.")

            scope = teacher_scope(request, cur)
            if scope:
                classes = _require_exam(cur, scope, exam_id)
                if class_id is not None and class_id not in classes:
                    raise HTTPException(403, "Class outside exam assignment.")
            conditions = ["ecs.exam_id = %s"]
            params = [exam_id]
            if class_id is not None:
                conditions.append("c.id = %s")
                params.append(class_id)
            if scope:
                ids = sorted({sid for sid, _, _ in scope.groups})
                conditions.append("ecs.class_subject_id IN (" + ",".join(["%s"] * len(ids)) + ")")
                params.extend(ids)
            if scope or not include_inactive:
                conditions.append("ecs.is_active = TRUE")

            cur.execute(
                f"""
                SELECT
                    ecs.id,
                    ecs.exam_id,
                    ecs.class_subject_id,
                    ecs.max_marks,
                    COALESCE(ecs.max_marks, e.default_max_marks) AS effective_max_marks,
                    ecs.is_active,
                    c.id AS class_id,
                    c.name AS class_name,
                    c.display_name AS class_display_name,
                    s.id AS subject_id,
                    s.name AS subject_name,
                    s.code AS subject_code
                FROM exam_class_subjects ecs
                INNER JOIN exams e ON ecs.exam_id = e.id
                INNER JOIN class_subjects cs ON ecs.class_subject_id = cs.id
                INNER JOIN classes c ON cs.class_id = c.id
                INNER JOIN subjects s ON cs.subject_id = s.id
                WHERE {' AND '.join(conditions)}
                ORDER BY c.sort_order ASC, c.id ASC, s.name ASC
                """,
                tuple(params),
            )
            return cur.fetchall()
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to load class subjects for exam %s", exam_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/exams")
def create_exam(payload: ExamCreate, request: Request):
    """Create an exam for selected classes and auto-populate exam_class_subjects."""
    clean_name = _validate_exam_fields(
        payload.name,
        payload.default_max_marks,
        payload.start_date,
        payload.end_date,
    )
    term = payload.term.strip() if payload.term and payload.term.strip() else None

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            active = _admin_exam_year(cur, request, writing=True, supplied=payload.academic_year)
            class_ids = _validate_class_ids(cur, payload.class_ids)

            cur.execute(
                """
                INSERT INTO exams (name, academic_year, term, start_date, end_date, default_max_marks)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (clean_name, active, term, payload.start_date, payload.end_date, payload.default_max_marks),
            )
            exam_id = cur.lastrowid

            for cid in class_ids:
                cur.execute(
                    "INSERT INTO exam_classes (exam_id, class_id) VALUES (%s, %s)",
                    (exam_id, cid),
                )

            subjects_created = _populate_exam_class_subjects(cur, exam_id, class_ids)
            conn.commit()

            return {
                "message": "Exam created successfully",
                "id": exam_id,
                "classes_count": len(class_ids),
                "subjects_count": subjects_created,
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to create exam")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.put("/exams/{exam_id}")
def update_exam(exam_id: int, payload: ExamUpdate, request: Request):
    """Update exam metadata and optionally sync participating classes."""
    clean_name = _validate_exam_fields(
        payload.name,
        payload.default_max_marks,
        payload.start_date,
        payload.end_date,
    )
    term = payload.term.strip() if payload.term and payload.term.strip() else None

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            _admin_exam_year(cur, request, exam_id, writing=True, supplied=payload.academic_year)
            cur.execute("SELECT id FROM exams WHERE id = %s", (exam_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Exam not found.")

            class_ids = _validate_class_ids(cur, payload.class_ids) if payload.class_ids is not None else None

            cur.execute(
                """
                UPDATE exams
                SET name = %s,
                    term = %s,
                    start_date = %s,
                    end_date = %s,
                    default_max_marks = %s
                WHERE id = %s
                """,
                (clean_name, term, payload.start_date, payload.end_date, payload.default_max_marks, exam_id),
            )

            if class_ids is not None:
                cur.execute("SELECT class_id FROM exam_classes WHERE exam_id = %s", (exam_id,))
                existing_cids = {r["class_id"] for r in cur.fetchall()}
                desired_cids = set(class_ids)

                removed_cids = existing_cids - desired_cids
                if removed_cids:
                    placeholders = ", ".join(["%s"] * len(removed_cids))
                    cur.execute(
                        f"""
                        DELETE FROM exam_class_subjects
                        WHERE exam_id = %s
                          AND class_subject_id IN (
                              SELECT id FROM class_subjects WHERE class_id IN ({placeholders})
                          )
                        """,
                        (exam_id, *removed_cids),
                    )
                    cur.execute(
                        f"DELETE FROM exam_classes WHERE exam_id = %s AND class_id IN ({placeholders})",
                        (exam_id, *removed_cids),
                    )

                added_cids = [cid for cid in class_ids if cid not in existing_cids]
                for cid in added_cids:
                    cur.execute(
                        "INSERT INTO exam_classes (exam_id, class_id) VALUES (%s, %s)",
                        (exam_id, cid),
                    )
                _populate_exam_class_subjects(cur, exam_id, class_ids)

            conn.commit()
            return {"message": "Exam updated successfully", "id": exam_id}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to update exam %s", exam_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/exams/{exam_id}/classes")
def add_exam_classes(exam_id: int, payload: ExamAddClasses, request: Request):
    """Add new classes to an existing exam and auto-generate their exam_class_subjects."""
    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            _admin_exam_year(cur, request, exam_id, writing=True)
            cur.execute("SELECT id FROM exams WHERE id = %s", (exam_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Exam not found.")

            class_ids = _validate_class_ids(cur, payload.class_ids)
            cur.execute("SELECT class_id FROM exam_classes WHERE exam_id = %s", (exam_id,))
            existing_cids = {r["class_id"] for r in cur.fetchall()}

            added_cids = [cid for cid in class_ids if cid not in existing_cids]
            for cid in added_cids:
                cur.execute(
                    "INSERT INTO exam_classes (exam_id, class_id) VALUES (%s, %s)",
                    (exam_id, cid),
                )

            subjects_created = _populate_exam_class_subjects(cur, exam_id, class_ids)
            conn.commit()
            return {
                "message": "Classes added to exam",
                "added_classes": len(added_cids),
                "subjects_created": subjects_created,
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to add classes to exam %s", exam_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/exams/{exam_id}/duplicate")
def duplicate_exam(exam_id: int, payload: ExamDuplicate, request: Request):
    """Duplicate an exam, its participating classes, and all exam_class_subjects settings under a new name."""
    clean_name = " ".join(payload.name.strip().split())
    if not clean_name:
        raise HTTPException(status_code=400, detail="New exam name is required.")

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            active = _admin_exam_year(cur, request, exam_id, writing=True)
            cur.execute(
                """
                SELECT academic_year, term, start_date, end_date, default_max_marks
                FROM exams
                WHERE id = %s
                """,
                (exam_id,),
            )
            src = cur.fetchone()
            if not src:
                raise HTTPException(status_code=404, detail="Exam not found.")

            cur.execute(
                """
                INSERT INTO exams (name, academic_year, term, start_date, end_date, default_max_marks)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    clean_name,
                    active,
                    src["term"],
                    src["start_date"],
                    src["end_date"],
                    src["default_max_marks"],
                ),
            )
            new_exam_id = cur.lastrowid

            cur.execute("SELECT class_id FROM exam_classes WHERE exam_id = %s", (exam_id,))
            class_rows = cur.fetchall()
            for r in class_rows:
                cur.execute(
                    "INSERT INTO exam_classes (exam_id, class_id) VALUES (%s, %s)",
                    (new_exam_id, r["class_id"]),
                )

            cur.execute(
                """
                SELECT class_subject_id, max_marks, is_active
                FROM exam_class_subjects
                WHERE exam_id = %s
                """,
                (exam_id,),
            )
            ecs_rows = cur.fetchall()
            for r in ecs_rows:
                cur.execute(
                    """
                    INSERT INTO exam_class_subjects (exam_id, class_subject_id, max_marks, is_active)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (new_exam_id, r["class_subject_id"], r["max_marks"], r["is_active"]),
                )

            conn.commit()
            return {
                "message": "Exam duplicated successfully",
                "id": new_exam_id,
                "name": clean_name,
                "classes_count": len(class_rows),
                "subjects_count": len(ecs_rows),
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to duplicate exam %s", exam_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.put("/exam-class-subjects/{ecs_id}")
def update_exam_class_subject(ecs_id: int, payload: ExamClassSubjectUpdate, request: Request):
    """Override max_marks (or reset to null for exam default) and toggle is_active."""
    if payload.max_marks is not None and payload.max_marks <= 0:
        raise HTTPException(status_code=400, detail="Max marks must be a positive number.")

    try:
        with db_cursor(dictionary=True) as (cur, _):
            cur.execute("SELECT exam_id FROM exam_class_subjects WHERE id=%s", (ecs_id,))
            parent = cur.fetchone()
            if not parent:
                raise HTTPException(404, "Exam subject not found.")
            exam_id = parent["exam_id"]
            _admin_exam_year(cur, request, exam_id, writing=True)
            cur.execute("SELECT id, max_marks, is_active FROM exam_class_subjects WHERE id = %s", (ecs_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Exam subject entry not found.")

            new_is_active = row["is_active"] if payload.is_active is None else payload.is_active
            cur.execute(
                """
                UPDATE exam_class_subjects
                SET max_marks = %s,
                    is_active = %s
                WHERE id = %s
                """,
                (payload.max_marks, new_is_active, ecs_id),
            )
            return {"message": "Exam subject updated successfully", "id": ecs_id}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to update exam_class_subject %s", ecs_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.delete("/exams/{exam_id}")
def delete_exam(exam_id: int, request: Request):
    """Delete an exam by ID."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            _admin_exam_year(cur, request, exam_id, writing=True)
            cur.execute("DELETE FROM exams WHERE id = %s", (exam_id,))
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Exam not found.")
            return {"message": "Exam deleted successfully"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete exam %s", exam_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.get("/exams/{exam_id}/results")
def get_exam_results(
    exam_id: int,
    class_subject_id: Optional[int] = None,
    class_id: Optional[int] = None,
    student_id: Optional[int] = None,
    request: Request = None,
):
    """Retrieve student results for an exam from `results`, filtered by active exam_class_subjects."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            _admin_exam_year(cur, request, exam_id)
            conditions = ["r.exam_id = %s", "ecs.is_active = TRUE"]
            params = [exam_id]
            scope = teacher_scope(request, cur)
            if scope:
                _require_exam(cur, scope, exam_id)
                groups = sorted(scope.groups)
                clause = "(" + " OR ".join(["(r.class_subject_id=%s AND TRIM(spd.class)=%s AND spd.section=%s)"] * len(groups)) + ")"
                values = tuple(v for group in groups for v in group)
                conditions.extend([clause, "c.name = TRIM(spd.class)"])
                params.extend(values)
            if class_subject_id is not None:
                conditions.append("r.class_subject_id = %s")
                params.append(class_subject_id)
            if class_id is not None:
                conditions.append("c.id = %s")
                params.append(class_id)
            if student_id is not None:
                conditions.append("r.student_id = %s")
                params.append(student_id)

            cur.execute(
                f"""
                SELECT
                    r.id,
                    r.exam_id,
                    r.student_id,
                    sd.full_name AS student_name,
                    spd.admission_no,
                    spd.section,
                    r.class_subject_id,
                    c.id AS class_id,
                    c.name AS class_name,
                    c.display_name AS class_display_name,
                    s.id AS subject_id,
                    s.name AS subject_name,
                    s.code AS subject_code,
                    r.marks_obtained,
                    r.max_marks,
                    r.updated_at
                FROM results r
                INNER JOIN exam_class_subjects ecs
                    ON ecs.exam_id = r.exam_id AND ecs.class_subject_id = r.class_subject_id
                INNER JOIN class_subjects cs ON r.class_subject_id = cs.id
                INNER JOIN classes c ON cs.class_id = c.id
                INNER JOIN subjects s ON cs.subject_id = s.id
                LEFT JOIN student_details sd ON r.student_id = sd.student_id
                LEFT JOIN student_personal_details spd ON r.student_id = spd.student_id
                WHERE {' AND '.join(conditions)}
                ORDER BY c.sort_order ASC, s.name ASC, r.marks_obtained DESC
                """,
                tuple(params),
            )
            return cur.fetchall()
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to load results for exam %s", exam_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.get("/exams/{exam_id}/result-sheet")
def get_exam_result_sheet(exam_id: int, class_id: int, class_subject_id: int, request: Request = None):
    """
    Return the class's students and their existing marks (if any) for an active
    (exam_id, class_subject_id) pair, along with the effective max_marks.
    """
    try:
        with db_cursor(dictionary=True) as (cur, _):
            _admin_exam_year(cur, request, exam_id)
            scope = teacher_scope(request, cur)
            clause, values = scope.enrollment_filter("TRIM(spd.class)", "spd.section", class_subject_id) if scope else ("TRUE", ())
            cur.execute(
                """
                SELECT
                    e.id AS exam_id,
                    e.name AS exam_name,
                    c.id AS class_id,
                    c.name AS class_name,
                    c.display_name AS class_display_name,
                    s.name AS subject_name,
                    s.code AS subject_code,
                    COALESCE(ecs.max_marks, e.default_max_marks) AS max_marks,
                    ecs.is_active
                FROM exam_class_subjects ecs
                INNER JOIN exams e ON ecs.exam_id = e.id
                INNER JOIN class_subjects cs ON ecs.class_subject_id = cs.id
                INNER JOIN classes c ON cs.class_id = c.id
                INNER JOIN subjects s ON cs.subject_id = s.id
                WHERE ecs.exam_id = %s
                  AND ecs.class_subject_id = %s
                  AND cs.class_id = %s
                """,
                (exam_id, class_subject_id, class_id),
            )
            meta = cur.fetchone()
            if not meta:
                raise HTTPException(status_code=404, detail="Exam subject not found for this class.")
            if not meta["is_active"]:
                raise HTTPException(status_code=400, detail="This subject is inactive for the selected exam.")

            cur.execute(
                """
                SELECT
                    sd.student_id,
                    sd.full_name AS student_name,
                    spd.admission_no,
                    spd.section,
                    r.id AS result_id,
                    r.marks_obtained,
                    r.max_marks AS saved_max_marks
                FROM student_details sd
                INNER JOIN student_personal_details spd ON sd.student_id = spd.student_id
                LEFT JOIN results r
                    ON r.exam_id = %s
                   AND r.class_subject_id = %s
                   AND r.student_id = sd.student_id
                WHERE TRIM(spd.class) = %s AND """ + clause + """
                ORDER BY sd.full_name ASC, sd.student_id ASC
                """,
                (exam_id, class_subject_id, meta["class_name"], *values),
            )
            students = cur.fetchall()
            return {
                "exam_id": meta["exam_id"],
                "exam_name": meta["exam_name"],
                "class_id": meta["class_id"],
                "class_name": meta["class_name"],
                "class_display_name": meta["class_display_name"],
                "class_subject_id": class_subject_id,
                "subject_name": meta["subject_name"],
                "subject_code": meta["subject_code"],
                "max_marks": meta["max_marks"],
                "students": students,
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to load result sheet for exam %s class_subject %s", exam_id, class_subject_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/exams/{exam_id}/results/batch")
def upsert_exam_results_batch(exam_id: int, payload: ResultBatchUpsert, request: Request = None):
    """
    Save/update marks for multiple students for an active exam_class_subject.
    Copies effective max_marks from exam_class_subjects (or exam default) at entry time.
    """
    if not payload.entries:
        raise HTTPException(status_code=400, detail="No marks provided to save.")

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            _admin_exam_year(cur, request, exam_id, writing=True)
            scope = teacher_scope(request, cur, writing=True)
            clause, values = scope.enrollment_filter("TRIM(spd.class)", "spd.section", payload.class_subject_id) if scope else ("TRUE", ())
            cur.execute(
                """
                SELECT
                    ecs.is_active,
                    COALESCE(ecs.max_marks, e.default_max_marks) AS effective_max_marks
                FROM exam_class_subjects ecs
                INNER JOIN exams e ON ecs.exam_id = e.id
                WHERE ecs.exam_id = %s AND ecs.class_subject_id = %s
                """,
                (exam_id, payload.class_subject_id),
            )
            ecs_row = cur.fetchone()
            if not ecs_row:
                raise HTTPException(status_code=404, detail="Exam subject not found for this exam.")
            if not ecs_row["is_active"]:
                raise HTTPException(status_code=400, detail="Cannot enter marks for an inactive exam subject.")

            effective_max = int(ecs_row["effective_max_marks"])

            seen_students = set()
            for entry in payload.entries:
                if entry.student_id in seen_students:
                    raise HTTPException(status_code=400, detail=f"Duplicate student ID {entry.student_id} in batch.")
                seen_students.add(entry.student_id)
                if entry.marks_obtained < 0 or entry.marks_obtained > effective_max:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Marks for student {entry.student_id} must be between 0 and {effective_max}.",
                    )

            cur.execute(
                """SELECT sd.student_id FROM student_details sd
                   JOIN student_personal_details spd ON spd.student_id = sd.student_id
                   JOIN classes c ON c.name = TRIM(spd.class)
                   JOIN class_subjects cs ON cs.class_id = c.id
                   WHERE cs.id = %s AND """ + clause + (" FOR SHARE" if scope else ""), (payload.class_subject_id, *values),
            )
            if seen_students.difference(row["student_id"] for row in cur.fetchall()):
                raise HTTPException(403 if scope else 400, "Every student must belong to the authorized class and section." if scope else "Every student must belong to the selected class.")

            for entry in payload.entries:
                cur.execute(
                    """
                    INSERT INTO results
                        (
                            exam_id,
                            student_id,
                            class_subject_id,
                            marks_obtained,
                            max_marks
                        )
                    VALUES (%s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE
                        marks_obtained = VALUES(marks_obtained),
                        max_marks = VALUES(max_marks)
                    """,
                    (
                        exam_id,
                        entry.student_id,
                        payload.class_subject_id,
                        entry.marks_obtained,
                        effective_max,
                    ),
                )

            conn.commit()
            return {
                "message": "Results saved successfully",
                "saved_count": len(payload.entries),
                "max_marks": effective_max,
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to save batch results for exam %s", exam_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.get("/exams/{exam_id}/students/{student_id}/report")
def get_student_exam_report(exam_id: int, student_id: int, request: Request = None):
    """Return a student's subject-wise marks, total, and percentage for a given exam."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            _admin_exam_year(cur, request, exam_id)
            scope = teacher_scope(request, cur)
            if scope:
                scope.require_student(cur, student_id)
                classes = _require_exam(cur, scope, exam_id)
                cur.execute("SELECT c.id FROM classes c JOIN student_personal_details sp ON TRIM(sp.class)=c.name WHERE sp.student_id=%s", (student_id,))
                student_class = cur.fetchone()
                if not student_class or student_class["id"] not in classes:
                    raise HTTPException(403, "Student outside exam assignment.")
            cur.execute("SELECT id, name, term, academic_year, start_date, end_date FROM exams WHERE id = %s", (exam_id,))
            exam = cur.fetchone()
            if not exam:
                raise HTTPException(status_code=404, detail="Exam not found.")

            cur.execute(
                """
                SELECT sd.student_id, sd.full_name, spd.admission_no, spd.class AS class_name, spd.section
                FROM student_details sd
                LEFT JOIN student_personal_details spd ON sd.student_id = spd.student_id
                WHERE sd.student_id = %s
                """,
                (student_id,),
            )
            student = cur.fetchone()
            if not student:
                raise HTTPException(status_code=404, detail="Student not found.")

            cur.execute(
                """
                SELECT
                    r.id,
                    r.class_subject_id,
                    s.name AS subject_name,
                    s.code AS subject_code,
                    r.marks_obtained,
                    r.max_marks
                FROM results r
                INNER JOIN exam_class_subjects ecs
                    ON ecs.exam_id = r.exam_id AND ecs.class_subject_id = r.class_subject_id
                INNER JOIN class_subjects cs ON r.class_subject_id = cs.id
                INNER JOIN subjects s ON cs.subject_id = s.id
                WHERE r.exam_id = %s
                  AND r.student_id = %s
                  AND ecs.is_active = TRUE
                ORDER BY s.name ASC
                """,
                (exam_id, student_id),
            )
            subjects = cur.fetchall()
            total_obtained = sum(int(item["marks_obtained"]) for item in subjects)
            total_max_marks = sum(int(item["max_marks"]) for item in subjects)
            percentage = round((total_obtained / total_max_marks) * 100, 2) if total_max_marks > 0 else 0.0

            return {
                "exam": exam,
                "student": student,
                "subjects": subjects,
                "total_obtained": total_obtained,
                "total_max_marks": total_max_marks,
                "percentage": percentage,
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to build report for exam %s student %s", exam_id, student_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.get("/students/{student_id}/marks")
def get_student_marks(student_id: int, request: Request = None):
    """Retrieve all examination results for one student from `results`."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            active = _admin_exam_year(cur, request)
            scope = teacher_scope(request, cur)
            if scope:
                scope.require_student(cur, student_id)
            cur.execute(
                """
                SELECT
                    r.id AS result_id,
                    r.exam_id,
                    r.class_subject_id,
                    r.student_id,
                    r.marks_obtained,
                    r.max_marks,
                    e.name AS exam_name,
                    e.term,
                    e.academic_year,
                    c.name AS class_name,
                    s.name AS subject,
                    s.code AS subject_code,
                    e.start_date AS exam_date
                FROM results r
                INNER JOIN exams e
                    ON r.exam_id = e.id
                INNER JOIN exam_class_subjects ecs
                    ON ecs.exam_id = r.exam_id AND ecs.class_subject_id = r.class_subject_id
                INNER JOIN class_subjects cs
                    ON r.class_subject_id = cs.id
                INNER JOIN classes c
                    ON cs.class_id = c.id
                INNER JOIN subjects s
                    ON cs.subject_id = s.id
                WHERE r.student_id = %s
                  AND ecs.is_active = TRUE AND (%s IS NULL OR e.academic_year IN (%s,%s))
                ORDER BY COALESCE(e.start_date, e.created_at) DESC, e.name, s.name
                """,
                (student_id, active, active, active[:5]+active[-2:] if active else None),
            )
            return cur.fetchall()
    except HTTPException:
        raise
    except Exception:
        logger.exception("Unable to retrieve marks for student %s", student_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")
