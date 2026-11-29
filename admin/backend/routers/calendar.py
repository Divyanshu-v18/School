"""
Unified academic calendar events and notices management router.
"""

import logging
from fastapi import APIRouter, HTTPException

from database import db_cursor
from models.calendar_event import CalendarEvent

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Calendar"])

CATEGORY_TO_EVENT_TYPE = {
    "holiday": "Holiday",
    "event": "Event",
    "meeting": "Meeting",
    "academic": "Exam",
    "general": "Other",
    "urgent": "Other",
}


@router.get("/calendar/events")
def get_calendar_events():
    """Retrieve all calendar events and notices ordered by pin, urgency, and date."""
    try:
        with db_cursor(database="school_management", dictionary=True) as (cur, _):
            cur.execute(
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
                    audience,
                    created_at
                FROM calendar_events
                ORDER BY is_pinned DESC, is_urgent DESC, start_date ASC, published_at DESC
                """
            )
            return cur.fetchall()
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )


@router.post("/calendar/events")
def add_calendar_event(event: CalendarEvent):
    """Add a new calendar event or notice."""
    event_type = CATEGORY_TO_EVENT_TYPE.get(event.category, "Event")
    try:
        with db_cursor(database="school_management") as (cur, _):
            cur.execute(
                """
                INSERT INTO calendar_events (
                    title,
                    description,
                    start_date,
                    end_date,
                    event_type,
                    category,
                    is_urgent,
                    is_pinned,
                    show_on_calendar,
                    audience
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    event.title,
                    event.description,
                    event.start_date,
                    event.end_date,
                    event_type,
                    event.category,
                    event.is_urgent,
                    event.is_pinned,
                    event.show_on_calendar,
                    event.audience,
                ),
            )
            return {
                "message": "Calendar event added successfully",
                "event_id": cur.lastrowid,
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )


@router.put("/calendar/events/{event_id}")
def update_calendar_event(event_id: int, event: CalendarEvent):
    """Update an existing calendar event or notice by ID."""
    event_type = CATEGORY_TO_EVENT_TYPE.get(event.category, "Event")
    try:
        with db_cursor(database="school_management") as (cur, _):
            cur.execute(
                """
                UPDATE calendar_events
                SET
                    title = %s,
                    description = %s,
                    start_date = %s,
                    end_date = %s,
                    event_type = %s,
                    category = %s,
                    is_urgent = %s,
                    is_pinned = %s,
                    show_on_calendar = %s,
                    audience = %s
                WHERE event_id = %s
                """,
                (
                    event.title,
                    event.description,
                    event.start_date,
                    event.end_date,
                    event_type,
                    event.category,
                    event.is_urgent,
                    event.is_pinned,
                    event.show_on_calendar,
                    event.audience,
                    event_id,
                ),
            )
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Calendar event not found")
            return {
                "message": "Calendar event updated successfully",
                "event_id": event_id,
            }
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )


@router.delete("/calendar/events/{event_id}")
def delete_calendar_event(event_id: int):
    """Delete a calendar event or notice by ID."""
    try:
        with db_cursor(database="school_management") as (cur, _):
            cur.execute("DELETE FROM calendar_events WHERE event_id = %s", (event_id,))
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Calendar event not found")
            return {"message": "Calendar event deleted successfully"}
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )
