"""
Attendance management router for students and teachers.
"""

import logging
from datetime import date
from typing import List, Optional
from rbac import teacher_scope
from fastapi import Request, APIRouter, HTTPException

from database import db_cursor
from services.staff_directory import roster
from models.attendance import Attendance, TeacherAttendance, StaffAttendance

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Attendance"])


@router.get("/attendance")
def get_attendance(
    request: Request,
    date_val: Optional[date] = None,
    class_name: Optional[str] = None,
    section: Optional[str] = None,
    student_id: Optional[int] = None,
):
    """Retrieve attendance filtered by date, class, section, or student."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            conditions = []
            params = []

            scope = teacher_scope(request, cur)
            if scope:
                clause, values = scope.enrollment_filter("attendance.class_name", "attendance.section")
                conditions.extend([clause, """EXISTS (SELECT 1 FROM student_personal_details sp
                    WHERE sp.student_id=attendance.student_id AND TRIM(sp.class)=attendance.class_name
                    AND sp.section=attendance.section)"""])
                params.extend(values)
            if student_id:
                conditions.append("student_id = %s")
                params.append(student_id)

            if date_val:
                conditions.append("date = %s")
                params.append(date_val)

            if class_name:
                conditions.append("class_name = %s")
                params.append(class_name)

            if section:
                conditions.append("section = %s")
                params.append(section)

            sql = (
                "SELECT attendance_id, student_id, student_name, "
                "class_name, section, date, status FROM attendance"
            )

            if conditions:
                sql += " WHERE " + " AND ".join(conditions)

            sql += " ORDER BY date DESC"

            cur.execute(sql, tuple(params))
            return cur.fetchall()

    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )

MAX_RECORDS_PER_REQUEST = 1000


@router.post("/attendance")
def save_attendance(records: List[Attendance], request: Request):
    """Save or update attendance for a list of students."""
    if len(records) > MAX_RECORDS_PER_REQUEST:
        raise HTTPException(status_code=400, detail="Too many records in one request.")
    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            scope = teacher_scope(request, cur, writing=True)
            if scope:
                clause, params = scope.enrollment_filter("TRIM(sp.class)", "sp.section")
                for r in records:
                    cur.execute("""SELECT d.full_name, TRIM(sp.class) AS class_name, sp.section
                        FROM student_personal_details sp JOIN student_details d USING(student_id)
                        WHERE sp.student_id=%s AND """ + clause + " FOR SHARE", (r.student_id, *params))
                    row = cur.fetchone()
                    if not row or (row["class_name"], row["section"]) != (r.class_name, r.section):
                        raise HTTPException(403, "Attendance outside assigned class or section.")
                    r.student_name = row["full_name"]
                    cur.execute("SELECT class_name, section FROM attendance WHERE student_id=%s AND date=%s FOR UPDATE",
                                (r.student_id, r.date))
                    previous = cur.fetchone()
                    if previous and (previous["class_name"], previous["section"]) != (r.class_name, r.section):
                        raise HTTPException(403, "Historical attendance belongs to another enrollment.")
            for r in records:
                cur.execute(
                    """
                    INSERT INTO attendance (student_id, student_name, class_name, section, date, status)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON DUPLICATE KEY UPDATE status = VALUES(status)
                    """,
                    (r.student_id, r.student_name, r.class_name, r.section, r.date, r.status),
                )
            conn.commit()  # all-or-nothing: either every record is saved or none
            return {"message": f"Recorded attendance for {len(records)} students"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.get("/teacher-attendance")
def get_teacher_attendance(
    request: Request,
    date_val: Optional[date] = None,
    teacher_id: Optional[int] = None,
):
    """Retrieve teacher attendance filtered by date or teacher."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            conditions = []
            params = []

            scope = teacher_scope(request, cur)
            if scope:
                if teacher_id is not None and teacher_id != scope.teacher_id:
                    raise HTTPException(403, "Only your own attendance is accessible.")
                teacher_id = scope.teacher_id
            if teacher_id is not None:
                conditions.append("teacher_id = %s")
                params.append(teacher_id)

            if date_val is not None:
                conditions.append("date = %s")
                params.append(date_val)
            elif teacher_id is None:
                # Default to today's date when no teacher_id is specified
                conditions.append("date = %s")
                params.append(date.today())

            sql = (
                "SELECT id, teacher_id, teacher_name, post, "
                "date, status, time_in, time_out FROM teacher_attendance"
            )
            if conditions:
                sql += " WHERE " + " AND ".join(conditions)
            sql += " ORDER BY date DESC, teacher_name"

            cur.execute(sql, tuple(params))
            return cur.fetchall()
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.post("/teacher-attendance")
def save_teacher_attendance(records: List[TeacherAttendance], request: Request):
    """Save or update attendance for a list of teachers."""
    if len(records) > MAX_RECORDS_PER_REQUEST:
        raise HTTPException(status_code=400, detail="Too many records in one request.")
    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            scope = teacher_scope(request, cur, writing=True)
            if scope and any(r.teacher_id != scope.teacher_id for r in records):
                raise HTTPException(403, "Only your own attendance can be marked.")
            for r in records:
                # time_in / time_out are optional: an existing record keeps its stored
                # times when none are sent, and a new record gets the default 09:00 / 16:00.
                cur.execute(
                    """
                    INSERT INTO teacher_attendance (teacher_id, teacher_name, post, date, status, time_in, time_out)
                    VALUES (%s, %s, %s, %s, %s, COALESCE(%s, '09:00'), COALESCE(%s, '16:00'))
                    ON DUPLICATE KEY UPDATE
                        status = VALUES(status),
                        time_in = COALESCE(%s, time_in),
                        time_out = COALESCE(%s, time_out)
                    """,
                    (r.teacher_id, scope.teacher_name if scope else r.teacher_name, r.post, r.date, r.status,
                     r.time_in, r.time_out, r.time_in, r.time_out),
                )
            conn.commit()
            return {"message": f"Recorded attendance for {len(records)} teachers"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.get("/staff-attendance/roster")
def staff_attendance_roster(request: Request):
    with db_cursor(dictionary=True) as (cur, _):
        scope = teacher_scope(request, cur)
        return [r for r in roster(cur) if not scope or r["teacher_id"] == scope.teacher_id]


@router.get("/staff-attendance")
def get_staff_attendance(request: Request, date_val: Optional[date] = None, staff_key: Optional[str] = None):
    with db_cursor(dictionary=True) as (cur, _):
        scope = teacher_scope(request, cur)
        filters, params = [], []
        if scope:
            filters.append("e.teacher_id=%s")
            params.append(scope.teacher_id)
        if staff_key is not None:
            filters.append("e.staff_key=%s")
            params.append(staff_key)
        if date_val is not None or staff_key is None:
            filters.append("a.date=%s")
            params.append(date_val or date.today())
        where = " WHERE " + " AND ".join(filters)
        cols = "SELECT e.staff_id,e.staff_key,a.date,a.status,a.time_in,a.time_out FROM staff_employees e "
        cur.execute(cols + "JOIN teacher_attendance a ON a.teacher_id=e.teacher_id" + where +
                    " UNION ALL " + cols + "JOIN staff_attendance a ON a.staff_id=e.staff_id" + where +
                    " ORDER BY date DESC,staff_id", tuple(params + params))
        return cur.fetchall()


@router.post("/staff-attendance")
def save_staff_attendance(records: List[StaffAttendance], request: Request):
    if len(records) > MAX_RECORDS_PER_REQUEST:
        raise HTTPException(400, "Too many attendance records.")
    with db_cursor(dictionary=True) as (cur, _):
        scope = teacher_scope(request, cur, writing=True)
        people = {r["staff_id"]: r for r in roster(cur)}
        for record in records:
            person = people.get(record.staff_id)
            if not person or (scope and person["teacher_id"] != scope.teacher_id):
                raise HTTPException(403, "Staff member outside attendance permissions.")
            if person["teacher_id"] is not None:
                cur.execute("""INSERT INTO teacher_attendance(teacher_id,teacher_name,post,date,status)
                    VALUES (%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE status=VALUES(status)""",
                    (person["teacher_id"],person["full_name"],person["post"],record.date,record.status))
            else:
                cur.execute("""INSERT INTO staff_attendance(staff_id,date,status) VALUES (%s,%s,%s)
                    ON DUPLICATE KEY UPDATE status=VALUES(status)""",(record.staff_id,record.date,record.status))
        return {"message": f"Recorded attendance for {len(records)} staff members"}
