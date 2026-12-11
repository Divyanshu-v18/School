"""
Dashboard statistics router.
Provides aggregated stats for students, teachers, classes, attendance, fees, exams, and notices.
"""

import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException

from database import db_cursor

logger = logging.getLogger(__name__)
IST = ZoneInfo("Asia/Kolkata")

router = APIRouter(tags=["Dashboard"])


def _build_attendance_stats(att_rows):
    """Return counts for supported attendance statuses only."""
    attendance_stats = {"Present": 0, "Absent": 0, "Late": 0}

    for row in att_rows:
        status = row.get("status")

        if status not in attendance_stats:
            logger.warning(
                "Unexpected attendance status %r in dashboard data; ignoring it",
                status,
            )
            continue

        attendance_stats[status] = row["count"]

    return attendance_stats


@router.get("/admin/dashboard-stats")
def get_dashboard_stats():
    """Retrieve aggregated counts, metrics, and recent activity for the dashboard."""
    try:
        with db_cursor(dictionary=True, autocommit=False) as (cur_s, connection):
            cur_s.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            cur_s.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT")
            cur_s.execute(
                "SELECT COUNT(*) AS total_students FROM student_details"
            )
            total_students = cur_s.fetchone()["total_students"]

            cur_s.execute(
                "SELECT COUNT(*) AS total_classes FROM classes"
            )
            total_classes = cur_s.fetchone()["total_classes"]

            cur_t = cur_s
            cur_t.execute(
                "SELECT COUNT(*) AS total_teachers FROM staff_employees WHERE category='teaching'"
            )
            total_teachers = cur_t.fetchone()["total_teachers"]

            today = datetime.now(IST).date()

            cur_a = cur_s
            cur_a.execute(
                "SELECT status, COUNT(*) AS count "
                "FROM attendance WHERE date = %s GROUP BY status",
                (today,),
            )
            att_rows = cur_a.fetchall()
            attendance_stats = _build_attendance_stats(att_rows)

            cur_a.execute(
                "SELECT COUNT(*) AS active_notices FROM calendar_events"
            )
            active_notices = cur_a.fetchone()["active_notices"]

            cur_a.execute(
                "SELECT COUNT(*) AS upcoming_exams "
                "FROM exams WHERE COALESCE(start_date, end_date) >= %s",
                (today,),
            )
            upcoming_exams = cur_a.fetchone()["upcoming_exams"]

            cur_a.execute(
                "SELECT COALESCE(SUM(amount_paid), 0) AS total_fees_collected "
                "FROM fee_payments WHERE status IN ('Paid', 'Partial') AND amount_paid > 0"
            )
            total_fees = cur_a.fetchone()["total_fees_collected"]

            cur_a.execute(
                """
                SELECT
                    event_id,
                    title,
                    description,
                    description AS content,
                    start_date,
                    end_date,
                    event_type,
                    category,
                    is_urgent,
                    is_pinned,
                    published_at,
                    show_on_calendar,
                    audience
                FROM calendar_events
                ORDER BY is_pinned DESC, is_urgent DESC, published_at DESC
                LIMIT 5
                """
            )
            recent_notices = cur_a.fetchall()

            cur_a.execute(
                """
                SELECT
                    event_id,
                    title,
                    description,
                    start_date,
                    end_date,
                    event_type,
                    category,
                    is_urgent,
                    is_pinned,
                    published_at,
                    show_on_calendar,
                    audience
                FROM calendar_events
                WHERE COALESCE(end_date, start_date) >= %s
                  AND show_on_calendar = TRUE
                ORDER BY is_pinned DESC, is_urgent DESC, start_date ASC
                LIMIT 5
                """,
                (today,),
            )
            upcoming_events = cur_a.fetchall()

            from routers.fees import fee_overview_from_cursor, _default_academic_year
            fee_year = _default_academic_year()
            fee_summary = fee_overview_from_cursor(cur_s, fee_year)["summary"]
            # End the read snapshot without persisting any unintended writes.
            connection.rollback()
        return {
            "fee_academic_year":fee_year, "fee_summary":fee_summary,
            "total_students": total_students,
            "total_teachers": total_teachers,
            "total_classes": total_classes,
            "attendance_today": attendance_stats,
            "active_notices": active_notices,
            "upcoming_exams": upcoming_exams,
            "total_fees_collected": float(total_fees),
            "recent_notices": recent_notices,
            "upcoming_events": upcoming_events,
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )
