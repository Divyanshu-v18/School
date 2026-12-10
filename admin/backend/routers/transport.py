"""
School transport management router.
Handles vehicles, drivers, and student bus route enrollments.
"""

import logging
from fastapi import APIRouter, HTTPException
import mysql.connector

from database import db_cursor
from models.transport import (
    TransportVehicle,
    TransportDriver,
    TransportStudent,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Transport"])


# ============================================================
# 1. TRANSPORT VEHICLES
# ============================================================

@router.get("/transport/vehicles")
def get_transport_vehicles():
    """Retrieve all transport vehicles along with assigned driver details."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            cur.execute(
                """
                SELECT
                    v.vehicle_id,
                    v.vehicle_number,
                    v.vehicle_type,
                    v.model_name,
                    v.capacity,
                    v.route_name,
                    v.fitness_expiry,
                    v.status,
                    d.driver_id,
                    d.full_name AS driver_name,
                    d.phone AS driver_phone
                FROM transport_vehicles v
                LEFT JOIN transport_drivers d
                    ON v.vehicle_id = d.vehicle_id
                ORDER BY v.vehicle_id DESC
                """
            )

            rows = cur.fetchall()

            for row in rows:
                if row.get("fitness_expiry"):
                    row["fitness_expiry"] = str(row["fitness_expiry"])

            return rows

    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.post("/transport/vehicles")
def add_transport_vehicle(vehicle: TransportVehicle):
    """Add a new transport vehicle."""
    try:
        with db_cursor() as (cur, _):
            cur.execute(
                """
                INSERT INTO transport_vehicles (
                    vehicle_number,
                    vehicle_type,
                    model_name,
                    capacity,
                    route_name,
                    fitness_expiry,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    vehicle.vehicle_number.strip().upper(),
                    vehicle.vehicle_type,
                    vehicle.model_name.strip(),
                    vehicle.capacity,
                    vehicle.route_name.strip(),
                    vehicle.fitness_expiry,
                    vehicle.status,
                ),
            )

            return {
                "message": "Vehicle added successfully",
                "vehicle_id": cur.lastrowid
            }

    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.delete("/transport/vehicles/{vehicle_id}")
def delete_transport_vehicle(vehicle_id: int):
    """Delete a transport vehicle by ID."""
    try:
        with db_cursor() as (cur, _):
            cur.execute(
                "DELETE FROM transport_vehicles WHERE vehicle_id = %s",
                (vehicle_id,)
            )

            if cur.rowcount == 0:
                raise HTTPException(
                    status_code=404,
                    detail="Vehicle not found"
                )

            return {"message": "Vehicle deleted successfully"}

    except mysql.connector.IntegrityError as err:
        if err.errno == 1451:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Cannot delete vehicle because drivers or students "
                    "are currently assigned to it."
                ),
            ) from err

        logger.exception("Unexpected vehicle integrity error")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        ) from err

    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


# ============================================================
# 2. TRANSPORT DRIVERS
# ============================================================

@router.get("/transport/drivers")
def get_transport_drivers():
    """Retrieve all transport drivers along with their assigned vehicle info."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            cur.execute(
                """
                SELECT
                    d.driver_id,
                    d.full_name,
                    d.phone,
                    d.license_number,
                    d.vehicle_id,
                    d.status,
                    v.vehicle_number,
                    v.vehicle_type,
                    v.route_name
                FROM transport_drivers d
                LEFT JOIN transport_vehicles v
                    ON d.vehicle_id = v.vehicle_id
                ORDER BY d.driver_id DESC
                """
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


@router.post("/transport/drivers")
def add_transport_driver(driver: TransportDriver):
    """Add a new transport driver."""
    try:
        with db_cursor() as (cur, _):
            cur.execute(
                """
                INSERT INTO transport_drivers (
                    full_name,
                    phone,
                    license_number,
                    vehicle_id,
                    status
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    driver.full_name.strip(),
                    driver.phone.strip(),
                    driver.license_number.strip().upper(),
                    driver.vehicle_id if driver.vehicle_id else None,
                    driver.status,
                ),
            )

            driver_id = cur.lastrowid

            cur.execute(
                """
                INSERT INTO staff_employees (
                    staff_key,
                    category,
                    driver_id
                )
                VALUES (%s, 'non_teaching', %s)
                """,
                (f"driver_{driver_id}", driver_id)
            )

            return {
                "message": "Driver added successfully",
                "driver_id": driver_id
            }

    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


@router.delete("/transport/drivers/{driver_id}")
def delete_transport_driver(driver_id: int):
    """Delete a transport driver while preserving financial history."""
    try:
        with db_cursor() as (cur, _):

            cur.execute(
                "SELECT driver_id FROM transport_drivers WHERE driver_id = %s",
                (driver_id,)
            )

            if not cur.fetchone():
                raise HTTPException(
                    status_code=404,
                    detail="Driver not found"
                )

            staff_key = f"driver_{driver_id}"

            cur.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM salary_payments
                WHERE staff_key = %s
                """,
                (staff_key,)
            )

            p_row = cur.fetchone()
            has_payments = (
                int(p_row["cnt"] if isinstance(p_row, dict) else p_row[0]) > 0
                if p_row else False
            )

            cur.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM salary_staff_components
                WHERE staff_key = %s
                """,
                (staff_key,)
            )

            c_row = cur.fetchone()
            has_components = (
                int(c_row["cnt"] if isinstance(c_row, dict) else c_row[0]) > 0
                if c_row else False
            )

            cur.execute(
                """
                SELECT 1
                FROM salary_staff_payment_profiles
                WHERE staff_key = %s
                """,
                (staff_key,)
            )

            has_bank = bool(cur.fetchone())

            cur.execute(
                """
                SELECT 1
                FROM staff_attendance a
                JOIN staff_employees e USING(staff_id)
                WHERE e.driver_id = %s
                LIMIT 1
                """,
                (driver_id,)
            )

            has_attendance = bool(cur.fetchone())

            if has_payments or has_components or has_bank or has_attendance:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Cannot delete driver with existing salary records "
                        "or salary structures. Preserving financial history "
                        "is required."
                    ),
                )

            cur.execute(
                "DELETE FROM transport_drivers WHERE driver_id = %s",
                (driver_id,)
            )

            return {"message": "Driver deleted successfully"}

    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


# ============================================================
# 3. TRANSPORT STUDENTS
# ============================================================

@router.get("/transport/students")
def get_transport_students():
    """
    Return every admitted student who requested school transport.

    Students without a transport_students row are Pending.
    Students with an assignment row are Assigned.
    """

    try:
        with db_cursor(dictionary=True) as (cur, _):

            cur.execute(
                """
                SELECT
                    sd.student_id,
                    sd.full_name,
                    sd.date_of_birth,
                    sd.gender,

                    spd.admission_no,
                    spd.class,
                    spd.section,
                    spd.transport_required,

                    sp.father_name,
                    sp.father_phone,
                    sp.mother_name,
                    sp.mother_phone,

                    sa.house_no,
                    sa.street,
                    sa.city,
                    sa.state,
                    sa.pincode,

                    ts.enrollment_id,
                    ts.route_name,
                    ts.pickup_drop_stop,
                    ts.vehicle_id,
                    ts.emergency_contact,
                    ts.created_at,

                    v.vehicle_number,
                    v.vehicle_type

                FROM student_details sd

                INNER JOIN student_personal_details spd
                    ON sd.student_id = spd.student_id

                LEFT JOIN student_parent_details sp
                    ON sd.student_id = sp.student_id

                LEFT JOIN student_address sa
                    ON sd.student_id = sa.student_id

                LEFT JOIN transport_students ts
                    ON sd.student_id = ts.student_id

                LEFT JOIN transport_vehicles v
                    ON ts.vehicle_id = v.vehicle_id

                WHERE spd.transport_required = 1

                ORDER BY
                    CASE
                        WHEN ts.enrollment_id IS NULL THEN 0
                        ELSE 1
                    END,
                    sd.student_id DESC
                """
            )

            rows = cur.fetchall()

        results = []

        for row in rows:

            is_assigned = row.get("enrollment_id") is not None

            for key in ("date_of_birth", "created_at"):
                if row.get(key) is not None:
                    row[key] = str(row[key])

            full_address = ", ".join(
                str(value)
                for value in (
                    row.get("house_no"),
                    row.get("street"),
                    row.get("city"),
                    row.get("state"),
                    row.get("pincode"),
                )
                if value not in (None, "")
            )

            results.append({

                "enrollment_id": row.get("enrollment_id"),

                "student_id": row["student_id"],
                "full_name": row.get("full_name") or "",
                "date_of_birth": row.get("date_of_birth") or "",
                "gender": row.get("gender") or "",

                "admission_no": row.get("admission_no") or "",
                "class": row.get("class") or "-",
                "section": row.get("section") or "",

                "father_name": row.get("father_name") or "",
                "father_phone": row.get("father_phone") or "",
                "mother_name": row.get("mother_name") or "",
                "mother_phone": row.get("mother_phone") or "",

                "house_no": row.get("house_no") or "",
                "street": row.get("street") or "",
                "city": row.get("city") or "",
                "state": row.get("state") or "",
                "pincode": row.get("pincode") or "",
                "full_address": full_address,

                "transport_status": (
                    "Assigned" if is_assigned else "Pending"
                ),
                "status": (
                    "Assigned" if is_assigned else "Pending"
                ),

                "route_name": row.get("route_name") or "",
                "pickup_drop_stop": row.get("pickup_drop_stop") or "",

                "vehicle_id": row.get("vehicle_id"),
                "vehicle_number": (
                    row.get("vehicle_number") or "Unassigned"
                ),
                "vehicle_type": row.get("vehicle_type") or "",

                "assignment_contact": row.get("emergency_contact"),

                "emergency_contact": (
                    row.get("emergency_contact")
                    or row.get("father_phone")
                    or row.get("mother_phone")
                    or "-"
                ),

                "created_at": row.get("created_at") or "",
            })

        return results

    except HTTPException:
        raise
    except Exception:
        logger.exception(
            "An internal error occurred while retrieving transport students"
        )

        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


# ============================================================
# 4. GET INDIVIDUAL STUDENT ASSIGNMENT
# ============================================================

@router.get("/transport/students/{student_id}")
def student_assignment(student_id: int):

    with db_cursor(dictionary=True) as (cur, _):

        cur.execute(
            """
            SELECT
                route_name,
                pickup_drop_stop,
                vehicle_id,
                emergency_contact
            FROM transport_students
            WHERE student_id = %s
            """,
            (student_id,)
        )

        return cur.fetchone()


# ============================================================
# 5. SAVE TRANSPORT ASSIGNMENT
# ============================================================

def save_assignment(cur, student_id, enrollment):

    cur.execute(
        """
        SELECT student_id
        FROM student_details
        WHERE student_id = %s
        FOR UPDATE
        """,
        (student_id,)
    )

    if not cur.fetchone():
        raise HTTPException(
            status_code=404,
            detail="Student not found"
        )

    if enrollment is None:

        cur.execute(
            "DELETE FROM transport_students WHERE student_id = %s",
            (student_id,)
        )

        return

    if enrollment.vehicle_id is not None:

        cur.execute(
            """
            SELECT vehicle_id
            FROM transport_vehicles
            WHERE vehicle_id = %s
            FOR UPDATE
            """,
            (enrollment.vehicle_id,)
        )

        if not cur.fetchone():
            raise HTTPException(
                status_code=422,
                detail="Selected vehicle no longer exists"
            )

    cur.execute(
        """
        INSERT INTO transport_students (
            student_id,
            route_name,
            pickup_drop_stop,
            vehicle_id,
            emergency_contact
        )
        VALUES (%s, %s, %s, %s, %s)

        ON DUPLICATE KEY UPDATE
            route_name = VALUES(route_name),
            pickup_drop_stop = VALUES(pickup_drop_stop),
            vehicle_id = VALUES(vehicle_id),
            emergency_contact = VALUES(emergency_contact)
        """,
        (
            student_id,
            enrollment.route_name.strip(),
            enrollment.pickup_drop_stop.strip(),
            enrollment.vehicle_id if enrollment.vehicle_id else None,
            (
                enrollment.emergency_contact.strip()
                if enrollment.emergency_contact
                else None
            ),
        ),
    )


# ============================================================
# 6. CREATE / UPDATE TRANSPORT ENROLLMENT
# ============================================================

@router.post("/transport/students")
def enroll_transport_student(enrollment: TransportStudent):
    """Enroll a student in school transport."""

    try:
        with db_cursor() as (cur, _):

            save_assignment(
                cur,
                enrollment.student_id,
                enrollment
            )

            return {
                "message": "Student transport enrollment saved successfully"
            }

    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")

        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )


# ============================================================
# 7. DELETE TRANSPORT ENROLLMENT
# ============================================================

@router.delete("/transport/students/{enrollment_id}")
def delete_transport_student(enrollment_id: int):
    """Remove a student transport enrollment by ID."""

    try:
        with db_cursor() as (cur, _):

            cur.execute(
                """
                DELETE FROM transport_students
                WHERE enrollment_id = %s
                """,
                (enrollment_id,)
            )

            if cur.rowcount == 0:
                raise HTTPException(
                    status_code=404,
                    detail="Student transport enrollment not found"
                )

            return {
                "message": "Student transport enrollment removed successfully"
            }

    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")

        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )