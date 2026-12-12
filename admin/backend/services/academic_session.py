"""Database-backed academic session. Callers own the transaction."""
import re
from uuid import uuid4

from fastapi import HTTPException


def canonical(value):
    match = re.fullmatch(r"([0-9]{4})-([0-9]{4}|[0-9]{2})", str(value).strip())
    if match:
        first, last = match.groups()
        end = int(first) + 1
        if 0 < int(first) < 9999 and last == f"{end:04d}"[-len(last):]:
            return f"{first}-{end:04d}"
    raise ValueError("Academic session must identify consecutive years.")


def setting_rows(cursor, *, lock=False):
    if lock:
        rows = {}
        # Settings initializes the revision row first. Acquire the same unique
        # keys in that order for every payment, payroll and exam transaction.
        for key in ("academic_session_revision", "academic_year"):
            cursor.execute("SELECT setting_key,setting_value FROM school_settings "
                           "WHERE setting_key=%s FOR UPDATE", (key,))
            row = cursor.fetchone()
            if row:
                rows[row["setting_key"]] = row["setting_value"]
        return rows
    cursor.execute(
        "SELECT setting_key,setting_value FROM school_settings "
        "WHERE setting_key IN ('academic_year','academic_session_revision') "
        "ORDER BY setting_key"
    )
    return {row["setting_key"]: row["setting_value"] for row in cursor.fetchall()}


def resolve(cursor, *, lock=False):
    rows = setting_rows(cursor, lock=lock)
    try:
        year = canonical(rows.get("academic_year"))
    except ValueError:
        raise HTTPException(409, {"code": "academic_session_unconfigured"}) from None
    return {"academic_year": year, "session_revision": rows.get("academic_session_revision", "0")}


def require_revision(actual, expected):
    if actual != expected:
        raise HTTPException(409, {"code": "academic_session_conflict"})


def change(cursor, value, expected):
    year = canonical(value)
    # The unique metadata row serializes first-time initialization as well as switches.
    cursor.execute("INSERT INTO school_settings(setting_key,setting_value) "
                   "VALUES ('academic_session_revision','0') ON DUPLICATE KEY UPDATE "
                   "setting_key=VALUES(setting_key)")
    rows = setting_rows(cursor, lock=True)
    require_revision(rows["academic_session_revision"], expected)
    if rows.get("academic_year") != year:
        cursor.execute("INSERT INTO school_settings(setting_key,setting_value) "
                       "VALUES ('academic_year',%s) ON DUPLICATE KEY UPDATE "
                       "setting_value=VALUES(setting_value)", (year,))
        cursor.execute("UPDATE school_settings SET setting_value=%s "
                       "WHERE setting_key='academic_session_revision'", (uuid4().hex,))

def checked_year(cursor, supplied=None, *, request=None, writing=False):
    session = resolve(cursor, lock=writing)
    if writing:
        revision = request.headers.get("X-Academic-Session-Revision") if request else None
        require_revision(session["session_revision"], revision)
    if supplied is not None and supplied != session["academic_year"]:
        raise HTTPException(409, {"code": "academic_session_conflict"})
    return session["academic_year"]
