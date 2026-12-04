"""
Class & section settings.

Classes live in the existing `classes` table (the same one Subjects and Exams use
through class_id). Sections live in `class_sections`. Students keep storing the
class NAME (for example "5", "NUR") and the section text, so existing queries work.
"""

import logging
import re

from rbac import teacher_scope
from fastapi import Request, APIRouter, HTTPException
from mysql.connector import IntegrityError
from pydantic import BaseModel

from database import db_cursor

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/settings/classes", tags=["Settings"])


# (table, class column, section column or None). A class or section that appears
# in any of these cannot be deleted. Add a line when you build a new feature
# that stores a class name.
CLASS_USAGE = [
    ("student_personal_details", "class", "section"),
    ("attendance", "class_name", "section"),
    ("timetable", "class_name", "section"),
    ("fee_structure", "class_name", None),
    ("fee_payments", "class_name", None),
]

# Tables that point to classes.id. They also block deleting a class.
CLASS_ID_USAGE = [("class_subjects", "class_id"), ("exam_classes", "class_id")]

_PRE_PRIMARY = ["KIDSCARE", "NURSERY", "NUR", "LKG", "UKG"]
_DISPLAY = {"KIDSCARE": "Kids Care", "NUR": "Nursery", "LKG": "LKG", "UKG": "UKG"}
_CLASS_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 \-]{0,19}$")
_SECTION_RE = re.compile(r"^[A-Za-z0-9]{1,10}$")


class ClassIn(BaseModel):
    name: str
    sections: list[str] = []


class SectionIn(BaseModel):
    section: str


# ---------------------------------------------------------------- helpers

def _norm_class(value: str) -> str:
    value = re.sub(r"\s+", " ", (value or "").strip()).upper()
    if not _CLASS_RE.match(value):
        raise HTTPException(
            status_code=422,
            detail="Class name can use letters, numbers, spaces and hyphens (max 20 characters).",
        )
    return value


def _norm_section(value: str) -> str:
    value = (value or "").strip().upper()
    if not _SECTION_RE.match(value):
        raise HTTPException(
            status_code=422,
            detail="Section can use letters and numbers only (max 10 characters).",
        )
    return value


def _display_name(name: str) -> str:
    if name in _DISPLAY:
        return _DISPLAY[name]
    if name[0].isdigit():
        return f"Class {name.title()}"
    return name.title()


def _sort_key(name: str):
    if name in _PRE_PRIMARY:
        return (0, _PRE_PRIMARY.index(name), name)
    match = re.match(r"\d+", name)
    if match:
        return (1, int(match.group()), name)
    return (2, 0, name)


def _load(cursor):
    cursor.execute("SELECT id, name, display_name, sort_order FROM classes ORDER BY sort_order, id")
    classes = cursor.fetchall()
    cursor.execute("SELECT class_id, section FROM class_sections ORDER BY section")
    by_class = {}
    for row in cursor.fetchall():
        by_class.setdefault(row["class_id"], []).append(row["section"])
    return [
        {
            "id": c["id"],
            "name": c["name"],
            "display_name": c["display_name"],
            "sections": by_class.get(c["id"], []),
        }
        for c in classes
    ]


def _renumber(cursor):
    """Keep display order tidy: pre-primary, then numeric classes, then the rest."""
    cursor.execute("SELECT id, name, sort_order FROM classes")
    rows = sorted(cursor.fetchall(), key=lambda r: _sort_key(r["name"]))
    for position, row in enumerate(rows, start=1):
        if row["sort_order"] != position:
            cursor.execute("UPDATE classes SET sort_order = %s WHERE id = %s", (position, row["id"]))


def _get_class(cursor, name, lock=False):
    cursor.execute(
        "SELECT id, name FROM classes WHERE name = %s" + (" FOR UPDATE" if lock else ""),
        (name,),
    )
    row = cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    return row


_USAGE_LABELS = {
    "student_personal_details": "students",
    "attendance": "attendance records",
    "timetable": "timetable slots",
    "fee_structure": "fee structure entries",
    "fee_payments": "fee payments",
    "class_subjects": "subject assignments",
    "exam_classes": "exams",
}


def _usage_summary(cursor, class_name, class_id=None, section=None):
    """Return text such as 'fee structure entries (1)', or '' when nothing uses it."""
    parts = []

    def count(sql, params, table):
        cursor.execute(sql, params)
        n = int(cursor.fetchone()["n"])
        if n:
            parts.append(f"{_USAGE_LABELS.get(table, table)} ({n})")

    for table, class_col, section_col in CLASS_USAGE:
        sql = f"SELECT COUNT(*) AS n FROM {table} WHERE `{class_col}` = %s"
        params = [class_name]
        if section is not None:
            if not section_col:
                continue
            sql += f" AND `{section_col}` = %s"
            params.append(section)
        count(sql, params, table)

    if section is None and class_id is not None:
        for table, id_col in CLASS_ID_USAGE:
            count(f"SELECT COUNT(*) AS n FROM {table} WHERE `{id_col}` = %s", [class_id], table)

    return ", ".join(parts)


# ------------------------------------------- used by other routers (students...)

def get_classes():
    with db_cursor(dictionary=True) as (cursor, _):
        return _load(cursor)


def validate_class_section(class_name, section):
    """Reject a class/section that is not set up in Settings. Empty values are allowed."""
    class_name = (class_name or "").strip()
    section = (section or "").strip()

    if not class_name and not section:
        return
    if section and not class_name:
        raise HTTPException(status_code=422, detail="Select a class before choosing a section.")

    cls = next((c for c in get_classes() if c["name"] == class_name), None)
    if cls is None:
        raise HTTPException(status_code=422, detail=f"Class {class_name} is not set up in Settings.")
    if section and section not in cls["sections"]:
        raise HTTPException(
            status_code=422,
            detail=f"Section {section} is not set up for Class {class_name}.",
        )


# -------------------------------------------------------------- endpoints

@router.get("")
def list_classes(request: Request):
    """All classes with their sections, in display order."""
    try:
        with db_cursor(dictionary=True) as (cursor, _):
            if request.state.user["role"] == "staff":
                return _load(cursor)
            scope = teacher_scope(request, cursor)
            rows = _load(cursor)
            if scope:
                for row in rows:
                    allowed = {sec for _, name, sec in scope.groups if name == row["name"]}
                    row["sections"] = [sec for sec in row["sections"] if sec in allowed]
                return [row for row in rows if row["sections"]]
            return rows
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to load classes")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("")
def add_class(body: ClassIn):
    name = _norm_class(body.name)
    sections = sorted({_norm_section(s) for s in body.sections})

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cursor, conn):
            cursor.execute("SELECT id FROM classes WHERE name = %s", (name,))
            if cursor.fetchone():
                raise HTTPException(status_code=409, detail=f"Class {name} already exists.")

            cursor.execute(
                "INSERT INTO classes (name, display_name, sort_order) VALUES (%s, %s, 0)",
                (name, _display_name(name)),
            )
            class_id = cursor.lastrowid
            for section in sections:
                cursor.execute(
                    "INSERT INTO class_sections (class_id, section) VALUES (%s, %s)",
                    (class_id, section),
                )
            _renumber(cursor)
            conn.commit()
            return _load(cursor)
    except HTTPException:
        raise
    except IntegrityError:
        raise HTTPException(status_code=409, detail=f"Class {name} already exists.")
    except Exception:
        logger.exception("Failed to add class")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/{class_name}/sections")
def add_section(class_name: str, body: SectionIn):
    class_name = _norm_class(class_name)
    section = _norm_section(body.section)

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cursor, conn):
            cls = _get_class(cursor, class_name, lock=True)
            cursor.execute(
                "SELECT id FROM class_sections WHERE class_id = %s AND section = %s",
                (cls["id"], section),
            )
            if cursor.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail=f"Section {section} already exists in Class {class_name}.",
                )
            cursor.execute(
                "INSERT INTO class_sections (class_id, section) VALUES (%s, %s)",
                (cls["id"], section),
            )
            conn.commit()
            return _load(cursor)
    except HTTPException:
        raise
    except IntegrityError:
        raise HTTPException(status_code=409, detail=f"Section {section} already exists.")
    except Exception:
        logger.exception("Failed to add section")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.delete("/{class_name}/sections/{section}")
def delete_section(class_name: str, section: str):
    class_name = _norm_class(class_name)
    section = _norm_section(section)

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cursor, conn):
            cls = _get_class(cursor, class_name, lock=True)
            cursor.execute(
                "SELECT id FROM class_sections WHERE class_id = %s AND section = %s",
                (cls["id"], section),
            )
            if cursor.fetchone() is None:
                raise HTTPException(status_code=404, detail="Section not found.")

            in_use = _usage_summary(cursor, class_name, section=section)
            if in_use:
                raise HTTPException(
                    status_code=409,
                    detail=f"Cannot delete Class {class_name}-{section}: still used in {in_use}.",
                )

            cursor.execute(
                "DELETE FROM class_sections WHERE class_id = %s AND section = %s",
                (cls["id"], section),
            )
            conn.commit()
            return _load(cursor)
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete section")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.delete("/{class_name}")
def delete_class(class_name: str):
    class_name = _norm_class(class_name)

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cursor, conn):
            cls = _get_class(cursor, class_name, lock=True)

            in_use = _usage_summary(cursor, class_name, class_id=cls["id"])
            if in_use:
                raise HTTPException(
                    status_code=409,
                    detail=f"Cannot delete Class {class_name}: still used in {in_use}.",
                )

            cursor.execute("DELETE FROM class_sections WHERE class_id = %s", (cls["id"],))
            cursor.execute("DELETE FROM classes WHERE id = %s", (cls["id"],))
            _renumber(cursor)
            conn.commit()
            return _load(cursor)
    except HTTPException:
        raise
    except IntegrityError:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete Class {class_name}: other records still use it.",
        )
    except Exception:
        logger.exception("Failed to delete class")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")
