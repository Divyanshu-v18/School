"""Canonical staff identity. Legacy teacher and transport IDs remain source references."""
import json
from fastapi import HTTPException


def roster(cursor):
    cursor.execute("""SELECT e.staff_id,e.staff_key,e.category AS section,e.teacher_id,e.driver_id,
        COALESCE(t.full_name,d.full_name,JSON_UNQUOTE(JSON_EXTRACT(e.profile,'$.full_name'))) AS full_name,
        COALESCE(p.post,IF(d.driver_id IS NULL,NULL,'School Bus Driver'),
                 JSON_UNQUOTE(JSON_EXTRACT(e.profile,'$.post')),
                 IF(e.category='teaching','Faculty','Employee')) AS post
        FROM staff_employees e LEFT JOIN teacher_details t ON t.teacher_id=e.teacher_id
        LEFT JOIN teacher_personal_details p ON p.teacher_id=e.teacher_id
        LEFT JOIN transport_drivers d ON d.driver_id=e.driver_id
        ORDER BY e.category,full_name,e.staff_id""")
    return cursor.fetchall()


def office_member(cursor, key, *, lock=False):
    cursor.execute("""SELECT * FROM staff_employees WHERE staff_key=%s AND category='non_teaching'"""
                   + (" FOR UPDATE" if lock else ""), (key,))
    row = cursor.fetchone()
    if not row or row["staff_key"] != key:
        raise HTTPException(404, "Non-teaching employee not found.")
    return row


def office_details(row):
    data = json.loads(row["profile"]) if isinstance(row["profile"], str) else row["profile"]
    return {**data, "staff_id": row["staff_id"], "staff_key": row["staff_key"],
            "cl_balance": data.get("cl"), "source": "employee",
            "address": {k: data.get(k) for k in ("house_no","street","city","state","pincode")},
            "professional": {k: data.get(k) for k in ("joining_no","aadhar_no","qualification")}}
