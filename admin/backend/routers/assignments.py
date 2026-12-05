"""Persistent assignment creation, publishing, audit history, and student delivery readiness (D01 + D02)."""

import logging
import os
from datetime import datetime, timezone
from typing import Literal, Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Body, HTTPException, Query, Request, Response
from mysql.connector import IntegrityError

from database import db_cursor
from models.assignment import AssignmentCreate, AssignmentTransitionRequest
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


def _utc_now() -> datetime:
    """Return a naive UTC datetime for MySQL DATETIME(6) columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _format_utc_iso(value) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        if "T" not in text and " " in text:
            text = text.replace(" ", "T", 1)
        if not text.endswith("Z") and "+" not in text:
            text += "Z"
        return text
    if hasattr(value, "isoformat"):
        if getattr(value, "tzinfo", None) is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value.isoformat() + "Z"
    return str(value)


def _normalize_assignment_row(row: Optional[dict]) -> Optional[dict]:
    if not row:
        return row
    if hasattr(row.get("due_date"), "isoformat"):
        row["due_date"] = row["due_date"].isoformat()
    for ts_col in ("published_at", "created_at", "updated_at"):
        row[ts_col] = _format_utc_iso(row.get(ts_col))
    return row


def _payload_tuple(title: str, class_id: int, section: Optional[str], class_subject_id: int, due_date, instructions: Optional[str]):
    return (
        title.strip(),
        int(class_id),
        section or None,
        int(class_subject_id),
        due_date.isoformat() if hasattr(due_date, "isoformat") else str(due_date),
        instructions.strip() if isinstance(instructions, str) and instructions.strip() else None,
    )


_ASSIGNMENT_SELECT = """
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
        a.status,
        a.published_at,
        a.published_by_user_id,
        pub.display_name AS published_by_name,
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
    LEFT JOIN app_users pub ON pub.user_id = a.published_by_user_id
"""


def _fetch_assignment_row(cur, assignment_id: int | None = None, request_key: str | None = None):
    where = "a.id = %s" if assignment_id is not None else "a.request_key = %s"
    param = assignment_id if assignment_id is not None else request_key
    cur.execute(f"{_ASSIGNMENT_SELECT} WHERE {where}", (param,))
    return _normalize_assignment_row(cur.fetchone())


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


def _verify_assignment_scope(cur, scope, *, class_id: int, class_name: str, section: Optional[str], class_subject_id: int):
    """Validate class_sections, class_subjects, and teacher_scope for a write/transition."""
    cur.execute("SELECT section FROM class_sections WHERE class_id = %s", (class_id,))
    valid_sections = {r["section"].upper() for r in cur.fetchall()}

    if section is not None and section not in valid_sections:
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
        (class_subject_id,),
    )
    cs = cur.fetchone()
    if not cs or cs["class_id"] != class_id:
        raise HTTPException(
            status_code=422,
            detail="Selected subject is not assigned to the chosen class.",
        )

    if scope is not None:
        authorized_sections = {
            sec.upper()
            for csid, cname, sec in scope.groups
            if csid == class_subject_id and cname == class_name
        }
        if section is not None:
            if section not in authorized_sections:
                raise HTTPException(
                    status_code=403,
                    detail="You are not authorized for this class, section, and subject.",
                )
        else:
            if not valid_sections or not valid_sections.issubset(authorized_sections):
                raise HTTPException(
                    status_code=403,
                    detail="All Sections requires verified authorization for every section in this class.",
                )


def _record_publication_event(
    cur,
    *,
    assignment_id: int,
    event_type: str,
    previous_status: str,
    new_status: str,
    principal: dict,
    performed_at: datetime,
    request_key: Optional[str],
):
    """Append an immutable publication transition event in the active transaction."""
    cur.execute(
        """
        INSERT INTO assignment_publication_events (
            assignment_id, event_type, previous_status, new_status,
            performed_by_user_id, performed_by_name, performed_at, request_key
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            assignment_id,
            event_type,
            previous_status,
            new_status,
            principal["id"],
            principal.get("name") or principal.get("username"),
            performed_at,
            request_key,
        ),
    )


def get_published_assignments_for_student(cur, student_id: int, *, limit: int = 50, offset: int = 0) -> list[dict]:
    """Resolve Published assignments for a student based on current class and section."""
    safe_limit = max(1, min(int(limit), _MAX_LIMIT))
    safe_offset = max(0, int(offset))

    cur.execute(
        """
        SELECT spd.student_id, spd.class AS class_name, spd.section
        FROM student_personal_details spd
        JOIN student_details sd ON sd.student_id = spd.student_id
        WHERE spd.student_id = %s
        """,
        (student_id,),
    )
    student = cur.fetchone()
    if not student or not student.get("class_name"):
        return []

    class_key = str(student["class_name"]).strip().upper()
    section_key = str(student["section"]).strip().upper() if student.get("section") else None

    cur.execute("SELECT id FROM classes WHERE UPPER(name) = %s", (class_key,))
    cls = cur.fetchone()
    if not cls:
        return []

    if section_key:
        section_clause = "AND (a.section IS NULL OR UPPER(a.section) = %s)"
        params: tuple = (cls["id"], section_key, safe_limit, safe_offset)
    else:
        section_clause = "AND a.section IS NULL"
        params = (cls["id"], safe_limit, safe_offset)

    cur.execute(
        f"""
        {_ASSIGNMENT_SELECT}
        WHERE a.status = 'Published'
          AND a.class_id = %s
          {section_clause}
        ORDER BY a.due_date ASC, a.id DESC
        LIMIT %s OFFSET %s
        """,
        params,
    )
    return [_normalize_assignment_row(r) for r in cur.fetchall()]


@router.get("/assignments")
def list_assignments(
    request: Request,
    class_id: Optional[int] = Query(default=None, gt=0),
    class_subject_id: Optional[int] = Query(default=None, gt=0),
    section: Optional[str] = Query(default=None, max_length=10),
    status: Optional[Literal["Draft", "Published"]] = Query(default=None),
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
            if status is not None:
                conditions.append("a.status = %s")
                params.append(status)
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
                {_ASSIGNMENT_SELECT}
                {where_sql}
                ORDER BY a.due_date ASC, a.id DESC
                LIMIT %s OFFSET %s
                """,
                tuple(params) + (limit, offset),
            )
            rows = [_normalize_assignment_row(r) for r in cur.fetchall()]
            return {"assignments": rows, "total": total, "limit": limit, "offset": offset}
    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to list assignments")
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/assignments", status_code=201)
def create_assignment(payload: AssignmentCreate, request: Request, response: Response):
    """Create and persist a new Draft assignment with RBAC, teacher scope, and idempotency."""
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

            _verify_assignment_scope(
                cur,
                scope,
                class_id=payload.class_id,
                class_name=cls["name"],
                section=payload.section,
                class_subject_id=payload.class_subject_id,
            )

            try:
                cur.execute(
                    """
                    INSERT INTO assignments (
                        title, class_id, section, class_subject_id,
                        due_date, instructions, status, request_key, created_by_user_id
                    ) VALUES (%s, %s, %s, %s, %s, %s, 'Draft', %s, %s)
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


def _transition_assignment(
    assignment_id: int,
    *,
    target_status: str,
    event_type: str,
    request: Request,
    payload: Optional[AssignmentTransitionRequest],
):
    """Atomically transition assignment status and append an immutable audit event.

    `published_at` and `published_by_user_id` on `assignments` reflect the current
    publication state (set on PUBLISH, cleared to NULL on UNPUBLISH), while
    `assignment_publication_events` permanently preserves every transition.
    """
    principal = getattr(request.state, "user", None)
    if not principal or not isinstance(principal.get("id"), int):
        raise HTTPException(status_code=401, detail="Authentication required.")

    req_key = payload.request_key if payload else None
    expected_status = payload.expected_status if payload else None

    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur, conn):
            scope = teacher_scope(request, cur, writing=True)

            cur.execute(
                """
                SELECT a.id, a.class_id, c.name AS class_name, a.section,
                       a.class_subject_id, a.due_date, a.status
                FROM assignments a
                JOIN classes c ON c.id = a.class_id
                WHERE a.id = %s
                FOR UPDATE
                """,
                (assignment_id,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Assignment not found.")

            _verify_assignment_scope(
                cur,
                scope,
                class_id=row["class_id"],
                class_name=row["class_name"],
                section=row["section"].upper() if row["section"] else None,
                class_subject_id=row["class_subject_id"],
            )

            # Check if this request_key already completed an earlier transition.
            if req_key:
                cur.execute(
                    """
                    SELECT event_id, assignment_id, event_type
                    FROM assignment_publication_events
                    WHERE request_key = %s
                    """,
                    (req_key,),
                )
                prior_event = cur.fetchone()
                if prior_event:
                    if prior_event["assignment_id"] != assignment_id or prior_event["event_type"] != event_type:
                        raise HTTPException(
                            status_code=409,
                            detail="Request key was already used for a different publication action.",
                        )
                    current = _fetch_assignment_row(cur, assignment_id=assignment_id)
                    return {"assignment": current, "idempotent_replay": True}

            current_status = row["status"]

            # Already in desired state -> safe idempotent replay without new audit event.
            if current_status == target_status:
                current = _fetch_assignment_row(cur, assignment_id=assignment_id)
                return {"assignment": current, "idempotent_replay": True}

            # Reject stale expected_status if the row was already moved by another actor.
            if expected_status is not None and current_status != expected_status:
                raise HTTPException(
                    status_code=409,
                    detail=f"Assignment status changed to {current_status}; refresh before retrying.",
                )

            if target_status == "Published":
                due_val = row["due_date"]
                if isinstance(due_val, str):
                    due_val = datetime.strptime(due_val, "%Y-%m-%d").date()
                school_today = _school_today()
                if due_val < school_today:
                    raise HTTPException(
                        status_code=422,
                        detail=f"Cannot publish an assignment whose due date is in the past (school date: {school_today.isoformat()}).",
                    )

            now_utc = _utc_now()
            if target_status == "Published":
                cur.execute(
                    """
                    UPDATE assignments
                    SET status = 'Published', published_at = %s, published_by_user_id = %s
                    WHERE id = %s
                    """,
                    (now_utc, principal["id"], assignment_id),
                )
            else:
                cur.execute(
                    """
                    UPDATE assignments
                    SET status = 'Draft', published_at = NULL, published_by_user_id = NULL
                    WHERE id = %s
                    """,
                    (assignment_id,),
                )

            _record_publication_event(
                cur,
                assignment_id=assignment_id,
                event_type=event_type,
                previous_status=current_status,
                new_status=target_status,
                principal=principal,
                performed_at=now_utc,
                request_key=req_key,
            )
            conn.commit()
            updated = _fetch_assignment_row(cur, assignment_id=assignment_id)
            return {"assignment": updated, "idempotent_replay": False}
    except HTTPException:
        raise
    except IntegrityError as exc:
        logger.exception("Integrity error transitioning assignment %s", assignment_id)
        raise HTTPException(status_code=409, detail="Assignment publication state conflict.") from exc
    except Exception:
        logger.exception("Failed to %s assignment %s", event_type.lower(), assignment_id)
        raise HTTPException(status_code=500, detail="An internal server error occurred.")


@router.post("/assignments/{assignment_id}/publish")
def publish_assignment(
    assignment_id: int,
    request: Request,
    payload: Optional[AssignmentTransitionRequest] = Body(default=None),
):
    """Publish a Draft assignment and record an immutable PUBLISH audit event."""
    return _transition_assignment(
        assignment_id,
        target_status="Published",
        event_type="PUBLISH",
        request=request,
        payload=payload,
    )


@router.post("/assignments/{assignment_id}/unpublish")
def unpublish_assignment(
    assignment_id: int,
    request: Request,
    payload: Optional[AssignmentTransitionRequest] = Body(default=None),
):
    """Unpublish a Published assignment back to Draft while preserving audit history."""
    return _transition_assignment(
        assignment_id,
        target_status="Draft",
        event_type="UNPUBLISH",
        request=request,
        payload=payload,
    )
