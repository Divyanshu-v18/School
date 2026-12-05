"""Persistent assignment creation and listing router (D01)."""

import logging
import os
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query, Request, Response
from mysql.connector import IntegrityError

from database import db_cursor
from models.assignment import AssignmentCreate
from rbac import teacher_scope

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Assignments"])

_DEFAULT_TZ = "Asia/Kolkata"
_MAX_LIMIT = 100


def _school_today():
    """Return today's date in the configured school timezone."""
    tz_name = os.getenv("SCHOOL_TIMEZONE", _DEFAULT_TZ).strip() or _DEFAULT_TZ
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo(_DEFAULT_TZ)
    return datetime.now(tz).date()


def _payload_tuple(title: str, class_id: int, section: Optional[str], class_subject_id: int, due_date, instructions: Optional[str]):
    return (
        title.strip(),
        int(class_id),
        section or None,
        int(class_subject_id),
        due_date.isoformat() if hasattr(due_date, "isoformat") else str(due_date),
        instructions.strip() if isinstance(instructions, str) and instructions.strip() else None,
    )


def _fetch_assignment_row(cur, assignment_id: int | None = None, request_key: str | None = None):
    where = "a.id = %s" if assignment_id is not None else "a.request_key = %s"
    param = assignment_id if assignment_id is not None else request_key
    cur.execute(
        f"""
        SELECT
            a.id,
            a.title,
            a.class_id,
            c.name AS class_name,
            c.display_name AS class_display_name,
            a.section,
            a.class_subject_id,
            cs.subject_id,
            s.name AS subject_name,
            s.code AS subject_code,
            cs.teacher_id,
            td.full_name AS teacher_name,
            a.due_date,
            a.instructions,
            a.request_key,
            a.created_by_user_id,
            u.display_name AS created_by_name,
            a.created_at,
            a.updated_at
        FROM assignments a
        JOIN classes c ON c.id = a.class_id
        JOIN class_subjects cs ON cs.id = a.class_subject_id
        JOIN subjects s ON s.id = cs.subject_id
        LEFT JOIN teacher_details td ON td.teacher_id = cs.teacher_id
        LEFT JOIN app_users u ON u.user_id = a.created_by_user_id
        WHERE {where}
        """,
        (param,),
    )
    row = cur.fetchone()
    if row:
        if hasattr(row.get("due_date"), "isoformat"):
            row["due_date"] = row["due_date"].isoformat()
        for ts_col in ("created_at", "updated_at"):
            if hasattr(row.get(ts_col), "isoformat"):
                row[ts_col] = row[ts_col].isoformat()
    return row


def _full_section_coverage(cur, scope, class_ids: set[int]) -> set[tuple[int, int]]:
    """Return (class_subject_id, class_id) pairs where teacher covers every section of the class."""
    if not scope or not scope.groups or not class_ids:
        return set()
    placeholders = ",".join(["%s"] * len(class_ids))
    cur.execute(
        f"""
        SELECT c.id AS class_id, c.name AS class_name, sec.section
        FROM classes c
        JOIN class_sections sec ON sec.class_id = c.id
        WHERE c.id IN ({placeholders})
        """,
        tuple(sorted(class_ids)),
    )
    sections_by_class: dict[int, set[str]] = {}
    name_by_class: dict[int, str] = {}
    for r in cur.fetchall():
        sections_by_class.setdefault(r["class_id"], set()).add(r["section"])
        name_by_class[r["class_id"]] = r["class_name"]

    covered: set[tuple[int, int]] = set()
    by_cs_class: dict[tuple[int, str], set[str]] = {}
    for csid, cname, sec in scope.groups:
        by_cs_class.setdefault((csid, cname), set()).add(sec)

    for cid, all_secs in sections_by_class.items():
        if not all_secs:
            continue
        cname = name_by_class[cid]
        for (csid, g_cname), auth_secs in by_cs_class.items():
            if g_cname == cname and all_secs.issubset(auth_secs):
                covered.add((csid, cid))
    return covered


@router.get("/assignments")
def list_assignments(
    request: Request,
    class_id: Optional[int] = Query(default=None, gt=0),
    class_subject_id: Optional[int] = Query(default=None, gt=0),
    section: Optional[str] = Query(default=None, max_length=10),
    limit: int = Query(default=50, ge=1, le=_MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
):
    """List persisted assignments, scoped to teacher permissions when role is teacher."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            scope = teacher_scope(request, cur)

            conditions = []
            params: list = []

            if class_id is not None:
                conditions.append("a.class_id = %s")
                params.append(class_id)
            if class_subject_id is not None:
                conditions.append("a.class_subject_id = %s")
                params.append(class_subject_id)
            if section is not None:
                sec_clean = section.strip().upper()
                if sec_clean == "ALL":
                    conditions.append("a.section IS NULL")
                elif sec_clean:
                    conditions.append("a.section = %s")
                    params.append(sec_clean)

            if scope is not None:
                if not scope.groups:
                    return {"assignments": [], "total": 0, "limit": limit, "offset": offset}

                cur.execute("SELECT id, name FROM classes")
                class_id_by_name = {r["name"]: r["id"] for r in cur.fetchall()}
                auth_class_ids = {
                    class_id_by_name[cname]
                    for _, cname, _ in scope.groups
                    if cname in class_id_by_name
                }
                full_cov = _full_section_coverage(cur, scope, auth_class_ids)

                sec_clauses = []
                for csid, _, sec in sorted(scope.groups):
                    sec_clauses.append("(a.class_subject_id = %s AND a.section = %s)")
                    params.extend([csid, sec])
                for csid, cid in sorted(full_cov):
                    sec_clauses.append("(a.class_subject_id = %s AND a.class_id = %s AND a.section IS NULL)")
                    params.extend([csid, cid])

                if not sec_clauses:
                    return {"assignments": [], "total": 0, "limit": limit, "offset": offset}
                conditions.append("(" + " OR ".join(sec_clauses) + ")")

            where_sql = ("WHERE " + " AND ".join(conditions)) if conditions else ""

            cur.execute(f"SELECT COUNT(*) AS total FROM assignments a {where_sql}", tuple(params))
            total = int((cur.fetchone() or {}).get("total") or 0)

            cur.execute(
                f"""
                SELECT
                    a.id,
                    a.title,
                    a.class_id,
                    c.name AS class_name,
                    c.display_name AS class_display_name,
                    a.section,
                    a.class_subject_id,
                    cs.subject_id,
                    s.name AS subject_name,
                    s.code AS subject_code,
                    cs.teacher_id,
                    td.full_name AS teacher_name,
                    a.due_date,
                    a.instructions,
                    a.request_key,
                    a.created_by_user_id,
                    u.display_name AS created_by_name,
                    a.created_at,
                    a.updated_at
                FROM assignments a
                JOIN classes c ON c.id = a.class_id
                JOIN class_subjects cs ON cs.id = a.class_subject_id
                JOIN subjects s ON s.id = cs.subject_id
                LEFT JOIN teacher_details td ON td.teacher_id = cs.teacher_id
                LEFT JOIN app_users u ON u.user_id = a.created_by_user_id
                {where_sql}
                ORDER BY a.due_date ASC, a.id DESC
                LIMIT %s OFFSET %s
                """,
                tuple(params) + (limit, offset),
            )
            rows = cur.fetchall()
            for row in rows:
                if hasattr(row.get("due_date"), "isoformat"):
                    row["due_date"] = row["due_date"].isoformat()
                for ts_col in ("created_at", "updated_at"):
                    if hasattr(row.get(ts_col), "isoformat"):
                        row[ts_col] = row[ts_col].isoformat()

            return {"assignments": rows, "total": total, "limit": limit, "offset": offset}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to list assignments")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/assignments", status_code=201)
def create_assignment(payload: AssignmentCreate, request: Request, response: Response):
    """Create and persist a new assignment with RBAC, teacher scope, and idempotency."""
    school_today = _school_today()
    if payload.due_date < school_today:
        raise HTTPException(
            status_code=422,
            detail=f"Due date cannot be in the past (school date: {school_today.isoformat()}).",
        )

    principal = getattr(request.state, "user", None)
    if not principal or not isinstance(principal.get("id"), int):
        raise HTTPException(status_code=401, detail="Authentication required.")

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            scope = teacher_scope(request, cur, writing=True)

            cur.execute("SELECT id, name, display_name FROM classes WHERE id = %s", (payload.class_id,))
            cls = cur.fetchone()
            if not cls:
                raise HTTPException(status_code=404, detail="Selected class does not exist.")

            cur.execute("SELECT section FROM class_sections WHERE class_id = %s", (payload.class_id,))
            valid_sections = {r["section"].upper() for r in cur.fetchall()}

            if payload.section is not None and payload.section not in valid_sections:
                raise HTTPException(
                    status_code=422,
                    detail="Selected section does not belong to the chosen class.",
                )

            cur.execute(
                """
                SELECT cs.id, cs.class_id, cs.subject_id, cs.teacher_id
                FROM class_subjects cs
                JOIN subjects s ON s.id = cs.subject_id
                WHERE cs.id = %s AND s.is_active = TRUE
                """,
                (payload.class_subject_id,),
            )
            cs = cur.fetchone()
            if not cs or cs["class_id"] != payload.class_id:
                raise HTTPException(
                    status_code=422,
                    detail="Selected subject is not assigned to the chosen class.",
                )

            if scope is not None:
                authorized_sections = {
                    sec.upper()
                    for csid, cname, sec in scope.groups
                    if csid == payload.class_subject_id and cname == cls["name"]
                }
                if payload.section is not None:
                    if payload.section not in authorized_sections:
                        raise HTTPException(
                            status_code=403,
                            detail="You are not authorized to create assignments for this class, section, and subject.",
                        )
                else:
                    if not valid_sections or not valid_sections.issubset(authorized_sections):
                        raise HTTPException(
                            status_code=403,
                            detail="All Sections requires verified authorization for every section in this class.",
                        )

            try:
                cur.execute(
                    """
                    INSERT INTO assignments (
                        title, class_id, section, class_subject_id,
                        due_date, instructions, request_key, created_by_user_id
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        payload.title,
                        payload.class_id,
                        payload.section,
                        payload.class_subject_id,
                        payload.due_date,
                        payload.instructions,
                        payload.request_key,
                        principal["id"],
                    ),
                )
                new_id = cur.lastrowid
                conn.commit()
                created = _fetch_assignment_row(cur, assignment_id=new_id)
                return {"assignment": created, "idempotent_replay": False}
            except IntegrityError as exc:
                conn.rollback()
                existing = _fetch_assignment_row(cur, request_key=payload.request_key)
                if not existing:
                    logger.exception("Integrity error creating assignment")
                    raise HTTPException(status_code=409, detail="Assignment could not be saved due to a conflict.") from exc

                incoming_sig = _payload_tuple(
                    payload.title,
                    payload.class_id,
                    payload.section,
                    payload.class_subject_id,
                    payload.due_date,
                    payload.instructions,
                )
                existing_sig = _payload_tuple(
                    existing["title"],
                    existing["class_id"],
                    existing["section"],
                    existing["class_subject_id"],
                    existing["due_date"],
                    existing["instructions"],
                )
                if incoming_sig != existing_sig:
                    raise HTTPException(
                        status_code=409,
                        detail="Request key was already used for a different assignment.",
                    ) from exc

                response.status_code = 200
                return {"assignment": existing, "idempotent_replay": True}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to create assignment")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")
