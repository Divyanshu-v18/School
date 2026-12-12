""" 
Student management router.
Handles listing, adding, viewing, updating, and deleting student records
across the student_details, student_personal_details, student_parent_details,
and student_address tables in the shivaji_school database.
"""

from datetime import date
from rbac import teacher_scope
from fastapi import Request, APIRouter, HTTPException, Query
from database import db_cursor
from mysql.connector import IntegrityError
from models.student import Student, StudentUpdate
from routers.transport import save_assignment
from routers.class_settings import validate_class_section

import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Students"])

_NON_CASCADING_STUDENT_TABLES = (
    "fee_payments",
    "fee_fine_waivers",
    "attendance",
    "results",
    "exam_results_legacy",
    "transport_students",
)


_DUPLICATE_MESSAGES = {
    "uq_admission_no": "This admission number is already used by another student.",
    "uq_aadhar_no_last_four": "These student Aadhaar last 4 digits are already used by another student.",
    "uq_apaar_no": "This APAAR number is already used by another student.",
    "uq_pen_no": "This PEN number is already used by another student.",
    "uq_father_aadhar": "These father Aadhaar last 4 digits are already used by another student.",
    "uq_mother_aadhar": "These mother Aadhaar last 4 digits are already used by another student.",
}


def _duplicate_detail(exc) -> str:
    """Turn a duplicate-key database error into a message the user can act on."""
    text = str(exc)

    for key, message in _DUPLICATE_MESSAGES.items():
        if key in text:
            return message

    return "A value you entered is already used by another student."


def _row_exists(cursor, table: str, student_id: int) -> bool:
    """True if the student already has a row in one of the detail tables."""
    cursor.execute(
        f"SELECT 1 AS found FROM {table} WHERE student_id = %s LIMIT 1",
        (student_id,),
    )
    return cursor.fetchone() is not None


@router.post("/students")
def add_student(student: Student):
    """Create a new student record with all related detail tables."""
    validate_class_section(student.class_name, student.section)

    try:
        with db_cursor(autocommit=False) as (cursor, conn):
            try:
                cursor.execute(
                    """
                    INSERT INTO student_details (
                        full_name,
                        date_of_birth,
                        gender,
                        category,
                        blood_group
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        student.full_name,
                        student.date_of_birth,
                        student.gender,
                        student.category,
                        student.blood_group,
                    ),
                )

                student_id = cursor.lastrowid

                cursor.execute(
                    """
                    INSERT INTO student_personal_details (
                        student_id,
                        admission_date,
                        admission_no,
                        aadhar_no_last_four,
                        apaar_no,
                        pen_no,
                        bpl,
                        class,
                        section,
                        transport_required
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        student_id,
                        student.admission_date,
                        student.admission_no,
                        student.aadhar_no_last_four,
                        student.apaar_no,
                        student.pen_no,
                        student.bpl,
                        student.class_name,
                        student.section,
                        student.transport_required,
                    ),
                )

                cursor.execute(
                    """
                    INSERT INTO student_parent_details (
                        student_id,
                        father_name,
                        father_aadhar_last_four,
                        father_phone,
                        mother_name,
                        mother_aadhar_last_four,
                        mother_phone
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        student_id,
                        student.father_name,
                        student.father_aadhar_last_four,
                        student.father_phone,
                        student.mother_name,
                        student.mother_aadhar_last_four,
                        student.mother_phone,
                    ),
                )

                cursor.execute(
                    """
                    INSERT INTO student_address (
                        address_id,
                        student_id,
                        house_no,
                        pincode,
                        street,
                        city,
                        state
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        student_id,
                        student_id,
                        student.house_no,
                        student.pincode,
                        student.street,
                        student.city,
                        student.state,
                    ),
                )

                # Fee structures define what is due.
                # Do not create placeholder fee_payments rows here.

                conn.commit()

                return {
                    "message": "Student added successfully",
                    "student_id": student_id,
                }

            except IntegrityError as exc:
                logger.warning(
                    "Duplicate value while saving a student: %s",
                    exc,
                )
                raise HTTPException(
                    status_code=409,
                    detail=_duplicate_detail(exc),
                )

            except Exception:
                logger.exception(
                    "Unexpected error while adding a student"
                )
                raise HTTPException(
                    status_code=500,
                    detail="An internal server error occurred.",
                )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Database operation failed in add_student"
        )
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )


@router.get("/students")
def get_students(
    class_name: str | None = None,
    request: Request = None,
):
    """Return a summarized list of all students (id, name, class, section)."""

    try:
        with db_cursor(dictionary=True) as (cursor, _):
            try:
                scope = teacher_scope(request, cursor)

                conditions, params = [], []

                if scope:
                    clause, values = scope.enrollment_filter(
                        "TRIM(spd.class)",
                        "spd.section",
                    )
                    conditions.append(clause)
                    params.extend(values)

                if class_name is not None:
                    conditions.append("TRIM(spd.class) = %s")
                    params.append(class_name)

                cursor.execute(
                    """
                    SELECT
                        sd.student_id,
                        sd.full_name,
                        spd.class,
                        spd.section
                    FROM student_details sd
                    LEFT JOIN student_personal_details spd
                        ON sd.student_id = spd.student_id
                    """
                    + (
                        " WHERE " + " AND ".join(conditions)
                        if conditions
                        else ""
                    )
                    + " ORDER BY sd.student_id",
                    tuple(params),
                )

                return cursor.fetchall()

            except HTTPException:
                raise

            except Exception:
                logger.exception(
                    "Unexpected error while retrieving students"
                )
                raise HTTPException(
                    status_code=500,
                    detail="An internal server error occurred.",
                )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Database operation failed in get_students"
        )
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )


@router.get("/students/details")
def get_student_details(student_id: int = Query(...)):
    """Return full details for a single student by ID."""

    try:
        with db_cursor(dictionary=True) as (cursor, _):
            try:
                cursor.execute(
                    """
                    SELECT
                        sd.student_id,
                        sd.full_name,
                        sd.date_of_birth,
                        sd.gender,
                        sd.category,
                        sd.blood_group,

                        EXISTS (
                            SELECT 1
                            FROM transport_students ts_check
                            WHERE ts_check.student_id = sd.student_id
                        ) AS transport_enrolled,

                        CASE
                            WHEN ts.enrollment_id IS NOT NULL
                            THEN 'Assigned'
                            ELSE NULL
                        END AS transport_status,

                        ts.pickup_drop_stop,
                        ts.route_name,
                        v.vehicle_number,

                        COALESCE(
                            NULLIF(ts.emergency_contact, ''),
                            sp.father_phone,
                            sp.mother_phone,
                            '-'
                        ) AS emergency_contact,

                        spd.admission_date,
                        spd.admission_no,
                        spd.aadhar_no_last_four,
                        spd.apaar_no,
                        spd.pen_no,
                        spd.bpl,
                        spd.class,
                        spd.section,
                        spd.transport_required,

                        sp.father_name,
                        sp.father_aadhar_last_four,
                        sp.father_phone,
                        sp.mother_name,
                        sp.mother_aadhar_last_four,
                        sp.mother_phone,

                        sa.house_no,
                        sa.pincode,
                        sa.street,
                        sa.city,
                        sa.state

                    FROM student_details sd

                    LEFT JOIN student_personal_details spd
                        ON sd.student_id = spd.student_id

                    LEFT JOIN student_parent_details sp
                        ON sd.student_id = sp.student_id

                    LEFT JOIN student_address sa
                        ON sd.student_id = sa.student_id

                    LEFT JOIN transport_students ts
                        ON sd.student_id = ts.student_id

                    LEFT JOIN transport_vehicles v
                        ON ts.vehicle_id = v.vehicle_id

                    WHERE sd.student_id = %s
                    """,
                    (student_id,),
                )

                student = cursor.fetchone()

                if not student:
                    raise HTTPException(
                        status_code=404,
                        detail="Student not found",
                    )

                return student

            except HTTPException:
                raise

            except Exception:
                logger.exception(
                    "Unexpected error while retrieving student details for %s",
                    student_id,
                )
                raise HTTPException(
                    status_code=500,
                    detail="An internal server error occurred.",
                )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Database operation failed in get_student_details"
        )
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )


@router.put("/students/{student_id}")
def update_student(
    student_id: int,
    student: StudentUpdate,
):
    """Update all fields for an existing student record."""

    validate_class_section(
        student.class_name,
        student.section,
    )

    try:
        with db_cursor(autocommit=False) as (cursor, conn):
            try:
                cursor.execute(
                    """
                    SELECT student_id
                    FROM student_details
                    WHERE student_id = %s
                    """,
                    (student_id,),
                )

                if not cursor.fetchone():
                    raise HTTPException(
                        status_code=404,
                        detail="Student not found",
                    )

                cursor.execute(
                    """
                    UPDATE student_details
                    SET
                        full_name = %s,
                        date_of_birth = %s,
                        gender = %s,
                        category = %s,
                        blood_group = %s
                    WHERE student_id = %s
                    """,
                    (
                        student.full_name,
                        student.date_of_birth,
                        student.gender,
                        student.category,
                        student.blood_group,
                        student_id,
                    ),
                )

                # Update or create the personal details row.
                if _row_exists(
                    cursor,
                    "student_personal_details",
                    student_id,
                ):
                    cursor.execute(
                        """
                        UPDATE student_personal_details
                        SET
                            admission_date = %s,
                            admission_no = %s,
                            aadhar_no_last_four = %s,
                            apaar_no = %s,
                            pen_no = %s,
                            bpl = %s,
                            class = %s,
                            section = %s,
                            transport_required = %s
                        WHERE student_id = %s
                        """,
                        (
                            student.admission_date,
                            student.admission_no,
                            student.aadhar_no_last_four,
                            student.apaar_no,
                            student.pen_no,
                            student.bpl,
                            student.class_name,
                            student.section,
                            student.transport_required,
                            student_id,
                        ),
                    )

                else:
                    cursor.execute(
                        """
                        INSERT INTO student_personal_details (
                            student_id,
                            admission_date,
                            admission_no,
                            aadhar_no_last_four,
                            apaar_no,
                            pen_no,
                            bpl,
                            class,
                            section,
                            transport_required
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            student_id,
                            student.admission_date,
                            student.admission_no,
                            student.aadhar_no_last_four,
                            student.apaar_no,
                            student.pen_no,
                            student.bpl,
                            student.class_name,
                            student.section,
                            student.transport_required,
                        ),
                    )

                # Update or create parent details.
                if _row_exists(
                    cursor,
                    "student_parent_details",
                    student_id,
                ):
                    cursor.execute(
                        """
                        UPDATE student_parent_details
                        SET
                            father_name = %s,
                            father_aadhar_last_four = %s,
                            father_phone = %s,
                            mother_name = %s,
                            mother_aadhar_last_four = %s,
                            mother_phone = %s
                        WHERE student_id = %s
                        """,
                        (
                            student.father_name,
                            student.father_aadhar_last_four,
                            student.father_phone,
                            student.mother_name,
                            student.mother_aadhar_last_four,
                            student.mother_phone,
                            student_id,
                        ),
                    )

                else:
                    cursor.execute(
                        """
                        INSERT INTO student_parent_details (
                            student_id,
                            father_name,
                            father_aadhar_last_four,
                            father_phone,
                            mother_name,
                            mother_aadhar_last_four,
                            mother_phone
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            student_id,
                            student.father_name,
                            student.father_aadhar_last_four,
                            student.father_phone,
                            student.mother_name,
                            student.mother_aadhar_last_four,
                            student.mother_phone,
                        ),
                    )

                # Update or create address details.
                if _row_exists(
                    cursor,
                    "student_address",
                    student_id,
                ):
                    cursor.execute(
                        """
                        UPDATE student_address
                        SET
                            house_no = %s,
                            pincode = %s,
                            street = %s,
                            city = %s,
                            state = %s
                        WHERE student_id = %s
                        """,
                        (
                            student.house_no,
                            student.pincode,
                            student.street,
                            student.city,
                            student.state,
                            student_id,
                        ),
                    )

                else:
                    cursor.execute(
                        """
                        INSERT INTO student_address (
                            address_id,
                            student_id,
                            house_no,
                            pincode,
                            street,
                            city,
                            state
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            student_id,
                            student_id,
                            student.house_no,
                            student.pincode,
                            student.street,
                            student.city,
                            student.state,
                        ),
                    )

                # Actual route/stop/vehicle assignment remains separate
                # from the student's transport_required preference.
                if "transport" in student.model_fields_set:
                    save_assignment(
                        cursor,
                        student_id,
                        student.transport,
                    )

                conn.commit()

                return {
                    "message": "Student updated successfully"
                }

            except HTTPException:
                raise

            except IntegrityError as exc:
                logger.warning(
                    "Duplicate value while saving a student: %s",
                    exc,
                )
                raise HTTPException(
                    status_code=409,
                    detail=_duplicate_detail(exc),
                )

            except Exception:
                logger.exception(
                    "Unexpected error while updating student %s",
                    student_id,
                )
                raise HTTPException(
                    status_code=500,
                    detail="An internal server error occurred.",
                )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Database operation failed in update_student"
        )
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )


@router.delete("/students/{student_id}")
def delete_student(student_id: int):
    """Permanently delete a student record by ID."""

    try:
        with db_cursor(autocommit=False) as (cursor, conn):
            try:
                cursor.execute(
                    """
                    SELECT student_id
                    FROM student_details
                    WHERE student_id = %s
                    """,
                    (student_id,),
                )

                if not cursor.fetchone():
                    raise HTTPException(
                        status_code=404,
                        detail="Student not found",
                    )

                for table in _NON_CASCADING_STUDENT_TABLES:
                    if _row_exists(
                        cursor,
                        table,
                        student_id,
                    ):
                        raise HTTPException(
                            409,
                            "This student has linked records and must be archived.",
                        )

                cursor.execute(
                    """
                    DELETE FROM student_details
                    WHERE student_id = %s
                    """,
                    (student_id,),
                )

                conn.commit()

                return {
                    "message": "Student deleted successfully"
                }

            except HTTPException:
                raise

            except Exception:
                logger.exception(
                    "Unexpected error while deleting student %s",
                    student_id,
                )
                raise HTTPException(
                    status_code=500,
                    detail="An internal server error occurred.",
                )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Database operation failed in delete_student"
        )
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )