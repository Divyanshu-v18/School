"""
Non-Teaching Staff Management router.
Handles listing, adding, viewing, updating, and deleting non-teaching personnel,
including administrative, transport/drivers, accounts, library, and support staff.
"""

import json
import logging
from uuid import uuid4
from services.staff_directory import office_member, office_details
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from database import db_cursor
from models.non_teaching_staff import NonTeachingStaffIn

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/non-teaching-staff", tags=["Non-Teaching Staff"])


def is_non_teaching_post(post: str) -> bool:
    """Check if designation belongs to non-teaching personnel."""
    if not post:
        return True
    p = post.strip().lower()
    non_teaching_keywords = [
        "driver", "peon", "clerk", "accountant", "librarian", "security",
        "guard", "cleaner", "sweeper", "employee", "admin", "attendant",
        "helper", "nurse", "office", "lab assistant", "receptionist",
        "manager", "counselor", "warden", "technician"
    ]
    for ntk in non_teaching_keywords:
        if ntk in p:
            return True

    teaching_keywords = [
        "teacher", "faculty", "pgt", "tgt", "prt", "lecturer",
        "professor", "headmaster", "principal", "instructor", "educator"
    ]
    for tk in teaching_keywords:
        if tk in p:
            return False

    return True


def get_department_for_post(post: str) -> str:
    """Infer school department based on designation/post."""
    p = (post or "").strip().lower()
    if "driver" in p or "transport" in p or "bus" in p:
        return "Transport"
    if "account" in p or "cashier" in p or "finance" in p:
        return "Finance & Accounts"
    if "librar" in p:
        return "Library"
    if "lab" in p:
        return "Laboratory"
    if "peon" in p or "cleaner" in p or "guard" in p or "security" in p or "attendant" in p or "sweeper" in p:
        return "Support & Maintenance"
    if "clerk" in p or "reception" in p or "office" in p or "admin" in p or "employee" in p:
        return "Administration"
    return "Support Staff"


def _get_setting(cursor, key: str, default=None):
    """Retrieve JSON-encoded setting from school_settings."""
    cursor.execute("SELECT setting_value FROM school_settings WHERE setting_key = %s", (key,))
    row = cursor.fetchone()
    if not row or not row.get("setting_value"):
        return default
    try:
        return json.loads(row["setting_value"])
    except Exception:
        return default


def _set_setting(cursor, key: str, value) -> None:
    """Store a JSON setting used by the staff directory views."""
    cursor.execute(
        """
        INSERT INTO school_settings (setting_key, setting_value)
        VALUES (%s, %s)
        ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)
        """,
        (key, json.dumps(value)),
    )


def _get_staff_profiles(cursor) -> dict:
    """Read per-staff metadata (blank optional fields and explicit department)."""
    profiles = _get_setting(cursor, "non_teaching_staff_profiles", default={})
    return profiles if isinstance(profiles, dict) else {}


def _is_blank(val) -> bool:
    return val is None or (isinstance(val, str) and not val.strip())


@router.get("")
def list_non_teaching_staff():
    """Return all non-teaching staff across the school."""
    try:
        with db_cursor(dictionary=True) as (cursor, _):
            staff_list = []

            # 1. Non-teaching staff from teacher_details / teacher_personal_details
            cursor.execute(
                """
                SELECT
                    td.teacher_id,
                    td.full_name,
                    e.staff_id, td.phone,
                    td.email,
                    td.gender,
                    tpd.post,
                    tpd.qualification,
                    tpd.date_of_joining,
                    tpd.cl
                FROM teacher_details td JOIN staff_employees e ON e.teacher_id=td.teacher_id AND e.category='non_teaching'
                LEFT JOIN teacher_personal_details tpd ON td.teacher_id = tpd.teacher_id
                ORDER BY td.teacher_id
                """
            )
            all_teachers = cursor.fetchall()
            profiles = _get_staff_profiles(cursor)
            for t in all_teachers:
                post = t.get("post") or "Employee"
                t_id = t["teacher_id"]
                meta = profiles.get(str(t_id), {})
                blanks = set(meta.get("blank_fields", []))
                staff_list.append({
                    "staff_key": f"teacher_{t_id}",
                    "raw_id": t_id,
                    "staff_id": t["staff_id"],
                    "full_name": t["full_name"],
                    "phone": t.get("phone") or "",
                    "email": t.get("email") or "",
                    "gender": t.get("gender") or "",
                    "post": post,
                    "department": meta.get("department") or get_department_for_post(post),
                    "qualification": None if "qualification" in blanks else t.get("qualification"),
                    "date_of_joining": None if "date_of_joining" in blanks else (str(t.get("date_of_joining")) if t.get("date_of_joining") else None),
                    "cl_balance": None if "cl" in blanks else t.get("cl"),
                    "source": "employee"
                })

            # 2. Transport drivers from transport_drivers
            try:
                cursor.execute(
                    """
                    SELECT e.staff_id,d.driver_id, d.full_name, d.phone, d.license_number, d.status,
                           v.vehicle_number, v.route_name
                    FROM transport_drivers d JOIN staff_employees e ON e.driver_id=d.driver_id
                    LEFT JOIN transport_vehicles v ON d.vehicle_id = v.vehicle_id
                    ORDER BY d.driver_id
                    """
                )
                drivers = cursor.fetchall()
                for d in drivers:
                    d_id = d["driver_id"]
                    staff_list.append({
                        "staff_key": f"driver_{d_id}",
                        "raw_id": d_id,
                        "staff_id": d["staff_id"],
                        "full_name": d["full_name"],
                        "phone": d.get("phone") or "-",
                        "email": f"driver{d_id}@abcpublic.edu",
                        "gender": "Male",
                        "post": "School Bus Driver",
                        "department": "Transport",
                        "qualification": "Commercial Driver License (DL)",
                        "date_of_joining": "2021-04-10",
                        "cl_balance": 10,
                        "license_number": d.get("license_number"),
                        "vehicle_number": d.get("vehicle_number"),
                        "status": d.get("status") or "Active",
                        "source": "driver"
                    })
            except Exception as exc:
                logger.warning("Error fetching drivers: %s", exc)

            cursor.execute("SELECT * FROM staff_employees WHERE category='non_teaching' AND teacher_id IS NULL AND driver_id IS NULL")
            for row in cursor.fetchall():
                detail = office_details(row)
                staff_list.append({k: detail.get(k) for k in ("staff_key","staff_id","full_name","post","department","phone","email","source")})
            return staff_list
    except Exception:
        logger.exception("Error listing non-teaching staff")
        raise HTTPException(status_code=500, detail="Could not retrieve non-teaching staff.")


@router.get("/{staff_key}")
def get_non_teaching_staff_details(staff_key: str):
    """Retrieve complete profile, address, and employment details for a non-teaching staff member."""
    try:
        with db_cursor(dictionary=True) as (cursor, _):
            member = office_member(cursor, staff_key)
            if member["profile"] is not None:
                return office_details(member)
            # Check if this is a driver
            if member["driver_id"] is not None:
                driver_id = member["driver_id"]
                cursor.execute(
                    """
                    SELECT d.*, v.vehicle_number, v.vehicle_type, v.route_name
                    FROM transport_drivers d
                    LEFT JOIN transport_vehicles v ON d.vehicle_id = v.vehicle_id
                    WHERE d.driver_id = %s
                    """,
                    (driver_id,)
                )
                driver = cursor.fetchone()
                if not driver:
                    raise HTTPException(status_code=404, detail="Staff member not found")

                return {
                    "staff_key": f"driver_{driver_id}",
                    "staff_id": member["staff_id"],
                    "full_name": driver["full_name"],
                    "phone": driver["phone"],
                    "email": f"driver{driver_id}@abcpublic.edu",
                    "gender": "Male",
                    "category": "General",
                    "blood_group": "B+",
                    "post": "School Bus Driver",
                    "department": "Transport",
                    "qualification": "Commercial Driver License",
                    "date_of_joining": "2021-04-10",
                    "cl_balance": 10,
                    "address": {
                        "house_no": "12",
                        "street": "Transport Staff Quarters",
                        "city": "City",
                        "state": "State",
                        "pincode": "110001"
                    },
                    "professional": {
                        "joining_no": f"DRV{100 + driver_id}",
                        "license_number": driver.get("license_number"),
                        "vehicle_number": driver.get("vehicle_number") or "Not assigned",
                        "route_name": driver.get("route_name") or "Standard Route",
                        "status": driver.get("status") or "Active"
                    },
                    "source": "driver"
                }

            # Check in teacher_details
            t_id = member["teacher_id"]
            cursor.execute(
                """
                SELECT
                    td.*,
                    tpd.date_of_joining,
                    tpd.joining_no,
                    tpd.aadhar_no,
                    tpd.qualification,
                    tpd.post,
                    tpd.cl,
                    ta.house_no,
                    ta.street,
                    ta.city,
                    ta.state,
                    ta.pincode
                FROM teacher_details td
                LEFT JOIN teacher_personal_details tpd ON td.teacher_id = tpd.teacher_id
                LEFT JOIN teacher_address ta ON td.teacher_id = ta.teacher_id
                WHERE td.teacher_id = %s
                """,
                (t_id,)
            )
            staff = cursor.fetchone()
            if not staff:
                raise HTTPException(status_code=404, detail="Staff member not found")

            post = staff.get("post") or "Employee"
            profiles = _get_staff_profiles(cursor)
            meta = profiles.get(str(t_id), {})
            blanks = set(meta.get("blank_fields", []))

            def val(field: str, raw):
                return None if field in blanks else (raw if raw not in ("",) else None)

            dob_raw = str(staff.get("date_of_birth")) if staff.get("date_of_birth") else None
            doj_raw = str(staff.get("date_of_joining")) if staff.get("date_of_joining") else None

            return {
                "staff_key": f"teacher_{t_id}",
                "staff_id": member["staff_id"],
                "full_name": staff["full_name"],
                "date_of_birth": val("date_of_birth", dob_raw),
                "phone": staff["phone"],
                "email": staff["email"],
                "gender": staff.get("gender") or "",
                "category": val("category", staff.get("category")),
                "blood_group": val("blood_group", staff.get("blood_group")),
                "post": post,
                "department": meta.get("department") or get_department_for_post(post),
                "qualification": val("qualification", staff.get("qualification")),
                "date_of_joining": val("date_of_joining", doj_raw),
                "cl_balance": val("cl", staff.get("cl")),
                "address": {
                    "house_no": val("house_no", staff.get("house_no")),
                    "street": val("street", staff.get("street")),
                    "city": val("city", staff.get("city")),
                    "state": val("state", staff.get("state")),
                    "pincode": val("pincode", staff.get("pincode")),
                },
                "professional": {
                    "joining_no": val("joining_no", staff.get("joining_no")),
                    "aadhar_no": val("aadhar_no", staff.get("aadhar_no")),
                    "status": "Active"
                },
                "source": "employee"
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Error getting non-teaching staff details for %s", staff_key)
        raise HTTPException(status_code=500, detail="Could not retrieve staff details.")


def check_office_contact(cursor, staff, exclude_key=""):
    cursor.execute("""SELECT teacher_id FROM teacher_details WHERE phone=%s OR email=%s
        UNION ALL SELECT staff_id FROM staff_employees WHERE staff_key<>%s
          AND (JSON_UNQUOTE(JSON_EXTRACT(profile,'$.phone'))=%s
            OR JSON_UNQUOTE(JSON_EXTRACT(profile,'$.email'))=%s) LIMIT 1""",
        (staff.phone, staff.email, exclude_key, staff.phone, staff.email))
    if cursor.fetchone():
        raise HTTPException(409, "Employee contact details already in use.")


@router.post("")
def add_non_teaching_staff(staff: NonTeachingStaffIn):
    """Register a new non-teaching staff member."""
    try:
        with db_cursor(dictionary=True, autocommit=True) as (cursor, _):
            check_office_contact(cursor, staff)
            key = "employee_" + uuid4().hex
            cursor.execute("INSERT INTO staff_employees(staff_key,category,profile) VALUES (%s,'non_teaching',%s)",
                           (key, staff.model_dump_json()))
            return {"message":"Staff member registered", "staff_id":cursor.lastrowid,"staff_key":key,
                    "full_name":staff.full_name,"post":staff.post,"department":staff.department}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Error adding non-teaching staff")
        raise HTTPException(status_code=500, detail="Could not add non-teaching staff.")


@router.put("/{staff_key}")
def update_non_teaching_staff(staff_key: str, staff: NonTeachingStaffIn):
    """Update details for an existing non-teaching staff member."""
    try:
        with db_cursor(dictionary=True, autocommit=True) as (cursor, _):
            member = office_member(cursor, staff_key, lock=True)
            if member["profile"] is not None:
                check_office_contact(cursor, staff, staff_key)
                cursor.execute("UPDATE staff_employees SET profile=JSON_MERGE_PATCH(profile,%s) WHERE staff_id=%s",
                               (staff.model_dump_json(exclude_unset=True),member["staff_id"]))
                return {"message":"Staff member updated successfully"}
            if staff_key.startswith("driver_"):
                driver_id = int(staff_key.replace("driver_", ""))
                cursor.execute(
                    """
                    UPDATE transport_drivers
                    SET full_name = %s, phone = %s
                    WHERE driver_id = %s
                    """,
                    (staff.full_name, staff.phone, driver_id)
                )
                return {"message": "Driver staff record updated successfully"}

            t_id = member["teacher_id"]
            profiles = _get_staff_profiles(cursor)
            existing_meta = profiles.get(str(t_id), {})
            blanks = set(existing_meta.get("blank_fields", []))

            editable_fields = ("category", "blood_group", "street", "city", "state", "pincode", "qualification", "cl")
            for f in editable_fields:
                if _is_blank(getattr(staff, f, None)):
                    blanks.add(f)
                else:
                    blanks.discard(f)
            if staff.date_of_birth is not None:
                blanks.discard("date_of_birth")

            cursor.execute("SELECT date_of_birth, category, blood_group FROM teacher_details WHERE teacher_id = %s", (t_id,))
            cur_td = cursor.fetchone() or {}
            cursor.execute("SELECT qualification, cl FROM teacher_personal_details WHERE teacher_id = %s", (t_id,))
            cur_tpd = cursor.fetchone() or {}
            cursor.execute("SELECT house_no, street, city, state, pincode FROM teacher_address WHERE teacher_id = %s", (t_id,))
            cur_ta = cursor.fetchone() or {}

            dob = staff.date_of_birth.isoformat() if staff.date_of_birth else (str(cur_td.get("date_of_birth")) if cur_td.get("date_of_birth") else "1992-01-01")
            category = (staff.category or "").strip() or cur_td.get("category") or "General"
            blood_group = (staff.blood_group or "").strip() or cur_td.get("blood_group") or "B+"
            cursor.execute(
                """
                UPDATE teacher_details
                SET full_name = %s, date_of_birth = %s, gender = %s, category = %s, blood_group = %s, phone = %s, email = %s
                WHERE teacher_id = %s
                """,
                (staff.full_name, dob, staff.gender, category, blood_group, staff.phone, staff.email, t_id)
            )

            qualification = ((staff.qualification or "").strip() or cur_tpd.get("qualification") or "")[:30]
            cl_val = staff.cl if staff.cl is not None else (cur_tpd.get("cl") if cur_tpd.get("cl") is not None else 0)
            cursor.execute(
                """
                UPDATE teacher_personal_details
                SET qualification = %s, post = %s, cl = %s
                WHERE teacher_id = %s
                """,
                (qualification, staff.post, cl_val, t_id)
            )

            cursor.execute(
                """
                UPDATE teacher_address
                SET house_no = %s, street = %s, city = %s, state = %s, pincode = %s
                WHERE teacher_id = %s
                """,
                (
                    (staff.house_no or "").strip() or cur_ta.get("house_no"),
                    (staff.street or "").strip() or "",
                    (staff.city or "").strip() or "",
                    (staff.state or "").strip() or "",
                    (staff.pincode or "").strip() or cur_ta.get("pincode") or "000000",
                    t_id,
                )
            )

            profiles[str(t_id)] = {
                "blank_fields": sorted(blanks),
                "department": (staff.department or "").strip() or existing_meta.get("department"),
            }
            _set_setting(cursor, "non_teaching_staff_profiles", profiles)

            return {"message": "Staff member updated successfully"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Error updating non-teaching staff")
        raise HTTPException(status_code=500, detail="Could not update staff member.")


@router.delete("/{staff_key}")
def delete_non_teaching_staff(staff_key: str):
    """Delete a non-teaching staff member."""
    try:
        with db_cursor(dictionary=True, autocommit=True) as (cursor, _):
            member = office_member(cursor, staff_key, lock=True)
            # Financial integrity check: Do not delete staff if salary records exist
            cursor.execute("SELECT COUNT(*) AS cnt FROM salary_payments WHERE staff_key = %s", (staff_key,))
            p_row = cursor.fetchone()
            has_payments = int(p_row["cnt"] if isinstance(p_row, dict) else p_row[0]) > 0 if p_row else False

            cursor.execute("SELECT COUNT(*) AS cnt FROM salary_staff_components WHERE staff_key = %s", (staff_key,))
            c_row = cursor.fetchone()
            has_components = int(c_row["cnt"] if isinstance(c_row, dict) else c_row[0]) > 0 if c_row else False

            cursor.execute("SELECT 1 FROM salary_staff_payment_profiles WHERE staff_key=%s", (staff_key,))
            has_bank = bool(cursor.fetchone())
            cursor.execute("SELECT 1 FROM staff_attendance WHERE staff_id=%s LIMIT 1", (member["staff_id"],))
            has_attendance = bool(cursor.fetchone())
            if member["teacher_id"] is not None:
                cursor.execute("SELECT 1 FROM teacher_attendance WHERE teacher_id=%s LIMIT 1",(member["teacher_id"],))
                has_attendance = has_attendance or bool(cursor.fetchall())
            if has_payments or has_components or has_bank or has_attendance:
                raise HTTPException(
                    status_code=409,
                    detail="Attendance or payroll records prevent deletion.",
                )

            if member["profile"] is not None:
                cursor.execute("DELETE FROM staff_employees WHERE staff_id=%s", (member["staff_id"],))
                return {"message":"Staff member deleted successfully"}
            if staff_key.startswith("driver_"):
                driver_id = int(staff_key.replace("driver_", ""))
                cursor.execute("DELETE FROM transport_drivers WHERE driver_id = %s", (driver_id,))
                return {"message": "Driver staff record deleted successfully"}

            t_id = member["teacher_id"]
            cursor.execute("DELETE FROM teacher_details WHERE teacher_id = %s", (t_id,))
            return {"message": "Staff member deleted successfully"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Error deleting non-teaching staff")
        raise HTTPException(status_code=500, detail="Could not delete staff member.")
