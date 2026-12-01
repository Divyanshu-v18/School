"""
Exams and exam results management router.
"""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException

from database import db_cursor
from models.exam import Exam, ExamResult

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Exams"])


def _resolve_exam_subject(cur, exam: Exam):
    """Resolve class_name, subject, and optional class_subject_id for an exam payload."""
    if exam.class_subject_id is not None:
        cur.execute(
            """
            SELECT cs.id, c.name AS class_name, s.name AS subject_name
            FROM class_subjects cs
            INNER JOIN classes c ON cs.class_id = c.id
            INNER JOIN subjects s ON cs.subject_id = s.id
            WHERE cs.id = %s
            """,
            (exam.class_subject_id,),
        )
        row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Assigned class subject not found.")
        return row["class_name"], row["subject_name"], exam.class_subject_id

    class_name = (exam.class_name or "").strip()
    subject = (exam.subject or "").strip()
    if not class_name or not subject:
        raise HTTPException(
            status_code=400,
            detail="Please provide a class and subject (or class_subject_id).",
        )
    return class_name, subject, None


@router.get("/exams")
def get_exams(class_name: Optional[str] = None):
    """Retrieve exams, optionally filtered by class name."""
    try:
        with db_cursor(database="school_management", dictionary=True) as (cur, _):
            base_select = """
                SELECT
                    e.exam_id,
                    e.exam_name,
                    COALESCE(c.name, e.class_name) AS class_name,
                    COALESCE(s.name, e.subject) AS subject,
                    s.code AS subject_code,
                    e.class_subject_id,
                    e.exam_date,
                    e.max_marks,
                    e.created_at
                FROM exams e
                LEFT JOIN class_subjects cs ON e.class_subject_id = cs.id
                LEFT JOIN classes c ON cs.class_id = c.id
                LEFT JOIN subjects s ON cs.subject_id = s.id
            """
            if class_name:
                cur.execute(
                    base_select + " WHERE COALESCE(c.name, e.class_name) = %s ORDER BY e.exam_date ASC",
                    (class_name,),
                )
            else:
                cur.execute(base_select + " ORDER BY e.exam_date ASC")
            return cur.fetchall()
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.post("/exams")
def add_exam(exam: Exam):
    """Schedule a new examination."""
    if exam.max_marks <= 0:
        raise HTTPException(status_code=400, detail="Maximum marks must be a positive number.")
    try:
        with db_cursor(database="school_management", dictionary=True) as (cur, _):
            class_name, subject, class_subject_id = _resolve_exam_subject(cur, exam)
            cur.execute(
                """
                INSERT INTO exams (exam_name, class_name, subject, class_subject_id, exam_date, max_marks)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (exam.exam_name, class_name, subject, class_subject_id, exam.exam_date, exam.max_marks),
            )
            return {"message": "Exam scheduled successfully", "exam_id": cur.lastrowid}
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.put("/exams/{exam_id}")
def update_exam(exam_id: int, exam: Exam):
    """Update an existing examination."""
    if exam.max_marks <= 0:
        raise HTTPException(status_code=400, detail="Maximum marks must be a positive number.")
    try:
        with db_cursor(database="school_management", dictionary=True) as (cur, _):
            cur.execute("SELECT exam_id FROM exams WHERE exam_id = %s", (exam_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Exam not found.")

            class_name, subject, class_subject_id = _resolve_exam_subject(cur, exam)
            cur.execute(
                """
                UPDATE exams
                SET exam_name = %s,
                    class_name = %s,
                    subject = %s,
                    class_subject_id = %s,
                    exam_date = %s,
                    max_marks = %s
                WHERE exam_id = %s
                """,
                (exam.exam_name, class_name, subject, class_subject_id, exam.exam_date, exam.max_marks, exam_id),
            )
            return {"message": "Exam updated successfully", "exam_id": exam_id}
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.delete("/exams/{exam_id}")
def delete_exam(exam_id: int):
    """Delete an exam by ID."""
    try:
        with db_cursor(database="school_management") as (cur, _):
            cur.execute("DELETE FROM exams WHERE exam_id = %s", (exam_id,))
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Exam not found")
            return {"message": "Exam deleted successfully"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.get("/exams/{exam_id}/results")
def get_exam_results(exam_id: int):
    """Retrieve all student results for a specific exam."""
    try:
        with db_cursor(database="school_management", dictionary=True) as (cur, _):
            cur.execute(
                "SELECT * FROM exam_results WHERE exam_id = %s ORDER BY marks_obtained DESC",
                (exam_id,),
            )
            return cur.fetchall()
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.post("/exams/{exam_id}/results")
def add_exam_result(exam_id: int, result: ExamResult):
    """Record an exam result for a student."""
    try:
        with db_cursor(database="school_management") as (cur, _):
            cur.execute(
                """
                INSERT INTO exam_results (exam_id, student_id, student_name, marks_obtained, grade)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (exam_id, result.student_id, result.student_name, result.marks_obtained, result.grade),
            )
            return {"message": "Exam result added successfully", "result_id": cur.lastrowid}
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.get("/students/{student_id}/marks")
def get_student_marks(student_id: int):
    """Retrieve all examination results for one student."""

    try:
        with db_cursor(database="school_management", dictionary=True) as (cur, _):

            cur.execute(
                """
                SELECT
                    er.result_id,
                    er.exam_id,
                    er.student_id,
                    er.student_name,
                    er.marks_obtained,
                    er.grade,
                    e.exam_name,
                    COALESCE(c.name, e.class_name) AS class_name,
                    COALESCE(s.name, e.subject) AS subject,
                    s.code AS subject_code,
                    e.class_subject_id,
                    e.exam_date,
                    e.max_marks

                FROM exam_results er

                INNER JOIN exams e
                    ON er.exam_id = e.exam_id
                LEFT JOIN class_subjects cs
                    ON e.class_subject_id = cs.id
                LEFT JOIN classes c
                    ON cs.class_id = c.id
                LEFT JOIN subjects s
                    ON cs.subject_id = s.id

                WHERE er.student_id = %s

                ORDER BY e.exam_date DESC, e.exam_name, COALESCE(s.name, e.subject)
                """,
                (student_id,)
            )

            return cur.fetchall()

    except Exception:
        logger.exception(
            "Unable to retrieve marks for student %s", student_id
        )
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )