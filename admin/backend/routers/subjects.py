"""
Global subjects, classes, and class-subject assignments router.
"""

import logging
import re
from typing import Optional

from rbac import teacher_scope
from fastapi import Request, APIRouter, HTTPException
from mysql.connector import IntegrityError

from database import db_cursor
from models.subject import (
    ClassSubjectBatchAssign,
    ClassSubjectCopy,
    ClassSubjectUpdate,
    SubjectCreate,
    SubjectUpdate,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Subjects"])


def normalize_subject_name(name: str) -> str:
    """Return lowercase, trimmed, space-collapsed subject name."""
    return " ".join(name.strip().lower().split())


def _generate_unique_code(cur, name: str) -> str:
    """Generate a unique 4-5 char uppercase code from name, appending numbers on collision."""
    letters_only = re.sub(r"[^A-Za-z]", "", name).upper()
    if len(letters_only) < 2:
        letters_only = re.sub(r"[^A-Za-z0-9]", "", name).upper() or "SUBJ"
    base = letters_only[:4] if len(letters_only) >= 4 else letters_only

    cur.execute("SELECT code FROM subjects WHERE code LIKE %s", (f"{base}%",))
    existing_codes = {row[0] if isinstance(row, tuple) else row["code"] for row in cur.fetchall()}

    if base not in existing_codes:
        return base

    suffix = 2
    while True:
        candidate = f"{base[: 20 - len(str(suffix))]}{suffix}"
        if candidate not in existing_codes:
            return candidate
        suffix += 1


def _validate_teacher_and_periods(cur, teacher_id: Optional[int], periods_per_week: Optional[int]) -> None:
    if periods_per_week is not None and periods_per_week <= 0:
        raise HTTPException(status_code=400, detail="Periods per week must be a positive number.")
    if teacher_id is not None:
        cur.execute("SELECT teacher_id FROM staff_employees WHERE category='teaching' AND teacher_id = %s", (teacher_id,))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Selected teacher was not found.")


# ── GLOBAL SUBJECTS ──────────────────────────────────────────────────────────

@router.get("/subjects")
def get_subjects(request: Request, search: Optional[str] = None):
    """Retrieve all global subjects with assigned class counts and class summaries."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            scope = teacher_scope(request, cur)
            params = []
            where_clause = ""
            if search and search.strip():
                term = f"%{search.strip()}%"
                where_clause = "WHERE (s.name LIKE %s OR s.code LIKE %s)"
                params.extend([term, term])

            cur.execute(
                f"""
                SELECT
                    s.id,
                    s.name,
                    s.normalized_name,
                    s.code,
                    s.description,
                    s.is_active,
                    s.created_at,
                    s.updated_at,
                    COUNT(cs.id) AS assigned_classes_count
                FROM subjects s
                LEFT JOIN class_subjects cs ON cs.subject_id = s.id
                {where_clause}
                GROUP BY s.id
                ORDER BY s.name ASC, s.id ASC
                """,
                tuple(params),
            )
            subjects = cur.fetchall()

            if subjects:
                subject_ids = [s["id"] for s in subjects]
                placeholders = ", ".join(["%s"] * len(subject_ids))
                cur.execute(
                    f"""
                    SELECT
                        cs.subject_id,
                        cs.id AS class_subject_id,
                        c.id AS class_id,
                        c.name AS class_name,
                        c.display_name,
                        cs.teacher_id,
                        td.full_name AS teacher_name,
                        cs.periods_per_week
                    FROM class_subjects cs
                    INNER JOIN classes c ON cs.class_id = c.id
                    LEFT JOIN teacher_details td ON cs.teacher_id = td.teacher_id
                    WHERE cs.subject_id IN ({placeholders})
                    ORDER BY c.sort_order ASC, c.id ASC
                    """,
                    tuple(subject_ids),
                )
                by_subject = {}
                for row in cur.fetchall():
                    by_subject.setdefault(row["subject_id"], []).append(
                        {
                            "class_subject_id": row["class_subject_id"],
                            "class_id": row["class_id"],
                            "name": row["class_name"],
                            "display_name": row["display_name"],
                            "teacher_id": row["teacher_id"],
                            "teacher_name": row["teacher_name"],
                            "periods_per_week": row["periods_per_week"],
                        }
                    )
                for s in subjects:
                    s["assigned_classes"] = by_subject.get(s["id"], [])

            if scope:
                ids = {subject for subject, _, _ in scope.groups}
                for subject in subjects:
                    assignments = [a for a in subject["assigned_classes"] if a["class_subject_id"] in ids]
                    subject.update(assigned_classes=assignments, assigned_classes_count=len(assignments))
                return [s for s in subjects if s["assigned_classes_count"]]
            return subjects
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to load subjects")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


def _validate_subject_assignments(cur, assignments):
    """Validate class_ids, teacher_ids, and periods_per_week for subject assignments."""
    if not assignments:
        return []

    seen_classes = set()
    class_ids = []
    teacher_ids = set()

    for item in assignments:
        if item.class_id in seen_classes:
            raise HTTPException(status_code=400, detail="Duplicate class selected in assignments.")
        seen_classes.add(item.class_id)
        class_ids.append(item.class_id)

        if item.periods_per_week is not None and item.periods_per_week <= 0:
            raise HTTPException(status_code=400, detail="Periods per week must be a positive number.")
        if item.teacher_id is not None:
            teacher_ids.add(item.teacher_id)

    c_placeholders = ", ".join(["%s"] * len(class_ids))
    cur.execute(
        f"SELECT id FROM classes WHERE id IN ({c_placeholders})",
        tuple(class_ids),
    )
    found_classes = {r["id"] for r in cur.fetchall()}
    if len(found_classes) != len(class_ids):
        raise HTTPException(status_code=404, detail="One or more selected classes were not found.")

    if teacher_ids:
        t_list = list(teacher_ids)
        t_placeholders = ", ".join(["%s"] * len(t_list))
        cur.execute(
            f"SELECT teacher_id FROM staff_employees WHERE category='teaching' AND teacher_id IN ({t_placeholders})",
            tuple(t_list),
        )
        found_teachers = {r["teacher_id"] for r in cur.fetchall()}
        if len(found_teachers) != len(t_list):
            raise HTTPException(status_code=404, detail="One or more selected teachers were not found.")

    return assignments


@router.post("/subjects")
def create_subject(payload: SubjectCreate):
    """Create a new global subject with an auto-generated unique code and optional class/teacher assignments."""
    clean_name = " ".join(payload.name.strip().split())
    if not clean_name:
        raise HTTPException(status_code=400, detail="Subject name is required.")

    norm_name = normalize_subject_name(clean_name)
    description = payload.description.strip() if payload.description and payload.description.strip() else None

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            cur.execute(
                "SELECT id FROM subjects WHERE normalized_name = %s",
                (norm_name,),
            )
            if cur.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail="A subject with this name already exists.",
                )

            assignments = _validate_subject_assignments(cur, payload.assignments or [])

            code = _generate_unique_code(cur, clean_name)
            cur.execute(
                """
                INSERT INTO subjects (name, normalized_name, code, description)
                VALUES (%s, %s, %s, %s)
                """,
                (clean_name, norm_name, code, description),
            )
            new_id = cur.lastrowid

            for item in assignments:
                notes = item.notes.strip() if item.notes and item.notes.strip() else None
                cur.execute(
                    """
                    INSERT INTO class_subjects (class_id, subject_id, teacher_id, periods_per_week, notes)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (item.class_id, new_id, item.teacher_id, item.periods_per_week, notes),
                )

            conn.commit()
            return {
                "message": "Subject created successfully",
                "id": new_id,
                "code": code,
                "assigned_count": len(assignments),
            }
    except HTTPException:
        raise
    except IntegrityError:
        raise HTTPException(status_code=409, detail="A subject with this name or code already exists.")
    except Exception:
        logger.exception("Failed to create subject")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.put("/subjects/{subject_id}")
def update_subject(subject_id: int, payload: SubjectUpdate):
    """Update a global subject and optionally sync its class-teacher assignments in one transaction."""
    clean_name = " ".join(payload.name.strip().split())
    if not clean_name:
        raise HTTPException(status_code=400, detail="Subject name is required.")

    norm_name = normalize_subject_name(clean_name)
    description = payload.description.strip() if payload.description and payload.description.strip() else None

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            cur.execute("SELECT id FROM subjects WHERE id = %s", (subject_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Subject not found.")

            cur.execute(
                "SELECT id FROM subjects WHERE normalized_name = %s AND id != %s",
                (norm_name, subject_id),
            )
            if cur.fetchone():
                raise HTTPException(
                    status_code=409,
                    detail="Another subject with this name already exists.",
                )

            if payload.assignments is not None:
                assignments = _validate_subject_assignments(cur, payload.assignments)
            else:
                assignments = None

            cur.execute(
                """
                UPDATE subjects
                SET name = %s,
                    normalized_name = %s,
                    description = %s
                WHERE id = %s
                """,
                (clean_name, norm_name, description, subject_id),
            )

            if assignments is not None:
                cur.execute(
                    "SELECT id, class_id FROM class_subjects WHERE subject_id = %s",
                    (subject_id,),
                )
                existing_by_class = {r["class_id"]: r["id"] for r in cur.fetchall()}
                desired_class_ids = {item.class_id for item in assignments}

                for cid, cs_id in existing_by_class.items():
                    if cid not in desired_class_ids:
                        cur.execute("DELETE FROM class_subjects WHERE id = %s", (cs_id,))

                for item in assignments:
                    notes = item.notes.strip() if item.notes and item.notes.strip() else None
                    if item.class_id in existing_by_class:
                        cur.execute(
                            """
                            UPDATE class_subjects
                            SET teacher_id = %s,
                                periods_per_week = COALESCE(%s, periods_per_week),
                                notes = COALESCE(%s, notes)
                            WHERE id = %s
                            """,
                            (item.teacher_id, item.periods_per_week, notes, existing_by_class[item.class_id]),
                        )
                    else:
                        cur.execute(
                            """
                            INSERT INTO class_subjects (class_id, subject_id, teacher_id, periods_per_week, notes)
                            VALUES (%s, %s, %s, %s, %s)
                            """,
                            (item.class_id, subject_id, item.teacher_id, item.periods_per_week, notes),
                        )

            conn.commit()
            return {"message": "Subject updated successfully", "id": subject_id}
    except HTTPException:
        raise
    except IntegrityError:
        raise HTTPException(status_code=409, detail="Another subject with this name already exists.")
    except Exception:
        logger.exception("Failed to update subject %s", subject_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.delete("/subjects/{subject_id}")
def delete_subject(subject_id: int):
    """Delete a global subject only if it is not assigned to any class."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            cur.execute("SELECT id, name FROM subjects WHERE id = %s", (subject_id,))
            subj = cur.fetchone()
            if not subj:
                raise HTTPException(status_code=404, detail="Subject not found.")

            cur.execute(
                "SELECT COUNT(*) AS cnt FROM class_subjects WHERE subject_id = %s",
                (subject_id,),
            )
            assigned_count = cur.fetchone()["cnt"]
            if assigned_count > 0:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Cannot delete '{subj['name']}' because it is still assigned to "
                        f"{assigned_count} class(es). Remove it from all classes first."
                    ),
                )

            cur.execute("DELETE FROM subjects WHERE id = %s", (subject_id,))
            return {"message": "Subject deleted successfully"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete subject %s", subject_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


# ── CLASSES & CLASS-SUBJECTS ─────────────────────────────────────────────────

@router.get("/classes")
def get_classes(request: Request):
    """Retrieve all classes ordered by sort_order, with assigned subject count."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            cur.execute(
                """
                SELECT
                    c.id,
                    c.name,
                    c.display_name,
                    c.sort_order,
                    COUNT(cs.id) AS subject_count
                FROM classes c
                LEFT JOIN class_subjects cs ON cs.class_id = c.id
                GROUP BY c.id
                ORDER BY c.sort_order ASC, c.id ASC
                """
            )
            rows = cur.fetchall()
            scope = teacher_scope(request, cur)
            if scope:
                for row in rows:
                    row["subject_count"] = len({sid for sid, name, _ in scope.groups if name == row["name"]})
                return [row for row in rows if row["subject_count"]]
            return rows
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to load classes")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.get("/classes/{class_id}/subjects")
def get_class_subjects(class_id: int, request: Request):
    """Retrieve all subjects assigned to a specific class."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            cur.execute(
                "SELECT id, name, display_name FROM classes WHERE id = %s",
                (class_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Class not found.")
            scope = teacher_scope(request, cur)
            if scope and row["name"] not in {name for _, name, _ in scope.groups}:
                raise HTTPException(403, "Class outside assignment.")

            cur.execute(
                """
                SELECT
                    cs.id,
                    cs.class_id,
                    cs.subject_id,
                    s.name AS subject_name,
                    s.code AS subject_code,
                    s.description,
                    cs.teacher_id,
                    td.full_name AS teacher_name,
                    cs.periods_per_week,
                    cs.notes,
                    cs.created_at,
                    cs.updated_at
                FROM class_subjects cs
                INNER JOIN subjects s ON cs.subject_id = s.id
                LEFT JOIN teacher_details td ON cs.teacher_id = td.teacher_id
                WHERE cs.class_id = %s
                ORDER BY s.name ASC, cs.id ASC
                """,
                (class_id,),
            )
            rows = cur.fetchall()
            if scope:
                ids = {sid for sid, _, _ in scope.groups}
                return [r for r in rows if r["id"] in ids]
            return rows
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to load subjects for class %s", class_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/class-subjects")
def assign_subject_to_classes(payload: ClassSubjectBatchAssign):
    """Assign a subject to one or more classes in a single transaction, skipping duplicates."""
    unique_class_ids = list(dict.fromkeys(payload.class_ids))
    if not unique_class_ids:
        raise HTTPException(status_code=400, detail="Select at least one class.")

    notes = payload.notes.strip() if payload.notes and payload.notes.strip() else None

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            cur.execute("SELECT id, name FROM subjects WHERE id = %s", (payload.subject_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Subject not found.")

            _validate_teacher_and_periods(cur, payload.teacher_id, payload.periods_per_week)

            placeholders = ", ".join(["%s"] * len(unique_class_ids))
            cur.execute(
                f"SELECT id, name, display_name FROM classes WHERE id IN ({placeholders}) ORDER BY sort_order ASC",
                tuple(unique_class_ids),
            )
            class_rows = cur.fetchall()
            class_map = {r["id"]: r for r in class_rows}
            missing = [cid for cid in unique_class_ids if cid not in class_map]
            if missing:
                raise HTTPException(status_code=404, detail="One or more selected classes were not found.")

            cur.execute(
                f"""
                SELECT class_id FROM class_subjects
                WHERE subject_id = %s AND class_id IN ({placeholders})
                """,
                (payload.subject_id, *unique_class_ids),
            )
            existing_class_ids = {r["class_id"] for r in cur.fetchall()}

            created = []
            skipped = []
            for cid in unique_class_ids:
                cinfo = class_map[cid]
                if cid in existing_class_ids:
                    skipped.append(
                        {
                            "class_id": cid,
                            "name": cinfo["name"],
                            "display_name": cinfo["display_name"],
                        }
                    )
                    continue

                cur.execute(
                    """
                    INSERT INTO class_subjects (class_id, subject_id, teacher_id, periods_per_week, notes)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (cid, payload.subject_id, payload.teacher_id, payload.periods_per_week, notes),
                )
                created.append(
                    {
                        "id": cur.lastrowid,
                        "class_id": cid,
                        "name": cinfo["name"],
                        "display_name": cinfo["display_name"],
                    }
                )

            conn.commit()
            return {
                "message": f"Assigned to {len(created)} class(es). Skipped {len(skipped)}.",
                "created": created,
                "skipped": skipped,
            }
    except HTTPException:
        raise
    except IntegrityError:
        raise HTTPException(status_code=409, detail="Duplicate class-subject assignment.")
    except Exception:
        logger.exception("Failed to assign subject %s to classes", payload.subject_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.put("/class-subjects/{assignment_id}")
def update_class_subject(assignment_id: int, payload: ClassSubjectUpdate):
    """Update teacher, periods per week, or notes for a class-subject assignment."""
    notes = payload.notes.strip() if payload.notes and payload.notes.strip() else None

    try:
        with db_cursor(dictionary=True) as (cur, _):
            cur.execute("SELECT id FROM class_subjects WHERE id = %s", (assignment_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Class-subject assignment not found.")

            _validate_teacher_and_periods(cur, payload.teacher_id, payload.periods_per_week)

            cur.execute(
                """
                UPDATE class_subjects
                SET teacher_id = %s,
                    periods_per_week = %s,
                    notes = %s
                WHERE id = %s
                """,
                (payload.teacher_id, payload.periods_per_week, notes, assignment_id),
            )
            return {"message": "Class subject updated successfully", "id": assignment_id}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to update class_subject %s", assignment_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.delete("/class-subjects/{assignment_id}")
def delete_class_subject(assignment_id: int):
    """Remove a subject assignment from a class without deleting the global subject."""
    try:
        with db_cursor() as (cur, _):
            cur.execute("DELETE FROM class_subjects WHERE id = %s", (assignment_id,))
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Class-subject assignment not found.")
            return {"message": "Subject removed from class successfully"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to remove class_subject %s", assignment_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/class-subjects/copy")
def copy_class_subjects(payload: ClassSubjectCopy):
    """Copy all subject assignments from a source class to target classes, skipping duplicates."""
    target_ids = [cid for cid in dict.fromkeys(payload.target_class_ids) if cid != payload.source_class_id]
    if not target_ids:
        raise HTTPException(status_code=400, detail="Select at least one target class different from the source class.")

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            cur.execute("SELECT id, display_name FROM classes WHERE id = %s", (payload.source_class_id,))
            if not cur.fetchone():
                raise HTTPException(status_code=404, detail="Source class not found.")

            placeholders = ", ".join(["%s"] * len(target_ids))
            cur.execute(
                f"SELECT id, name, display_name FROM classes WHERE id IN ({placeholders}) ORDER BY sort_order ASC",
                tuple(target_ids),
            )
            target_map = {r["id"]: r for r in cur.fetchall()}
            if len(target_map) != len(target_ids):
                raise HTTPException(status_code=404, detail="One or more target classes were not found.")

            cur.execute(
                """
                SELECT cs.subject_id, s.name AS subject_name, cs.teacher_id, cs.periods_per_week, cs.notes
                FROM class_subjects cs
                INNER JOIN subjects s ON cs.subject_id = s.id
                WHERE cs.class_id = %s
                """,
                (payload.source_class_id,),
            )
            source_rows = cur.fetchall()
            if not source_rows:
                return {
                    "message": "Source class has no subjects to copy.",
                    "created": [],
                    "skipped": [],
                }

            cur.execute(
                f"SELECT class_id, subject_id FROM class_subjects WHERE class_id IN ({placeholders})",
                tuple(target_ids),
            )
            existing_pairs = {(r["class_id"], r["subject_id"]) for r in cur.fetchall()}

            created = []
            skipped = []
            for tid in target_ids:
                tinfo = target_map[tid]
                for src in source_rows:
                    if (tid, src["subject_id"]) in existing_pairs:
                        skipped.append(
                            {
                                "class_id": tid,
                                "display_name": tinfo["display_name"],
                                "subject_id": src["subject_id"],
                                "subject_name": src["subject_name"],
                            }
                        )
                        continue

                    cur.execute(
                        """
                        INSERT INTO class_subjects (class_id, subject_id, teacher_id, periods_per_week, notes)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (tid, src["subject_id"], src["teacher_id"], src["periods_per_week"], src["notes"]),
                    )
                    created.append(
                        {
                            "id": cur.lastrowid,
                            "class_id": tid,
                            "display_name": tinfo["display_name"],
                            "subject_id": src["subject_id"],
                            "subject_name": src["subject_name"],
                        }
                    )

            conn.commit()
            return {
                "message": f"Copied {len(created)} assignment(s). Skipped {len(skipped)} duplicate(s).",
                "created": created,
                "skipped": skipped,
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to copy class subjects from %s", payload.source_class_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")
