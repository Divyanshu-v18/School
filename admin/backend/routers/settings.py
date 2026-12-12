"""
School administration settings router.
"""

import logging
from fastapi import APIRouter, Header, HTTPException
from services import academic_session
from database import db_cursor
from models.safe import validate_settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Settings"])


@router.get("/settings")
def get_settings():
    """Retrieve all school settings as key-value pairs."""
    try:
        with db_cursor(dictionary=True) as (cur, _):
            cur.execute("SELECT setting_key, setting_value FROM school_settings WHERE setting_key <> 'fee_audit_logs'")
            rows = cur.fetchall()
            return {r["setting_key"]: r["setting_value"] for r in rows}
    except HTTPException:
        raise
    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred."
        )



@router.get("/settings/academic-session")
def get_academic_session():
    with db_cursor(dictionary=True) as (cursor, _):
        return academic_session.resolve(cursor)


@router.post("/settings")
def save_settings(settings: dict, x_academic_session_revision: str | None = Header(None)):
    """Save or update key-value school settings."""

    # Only validation errors should return HTTP 422.
    try:
        if any(key.strip().casefold() == "fee_audit_logs" for key in settings):
            raise ValueError("Historical fee audit storage is read-only.")
        cleaned_settings = validate_settings(settings)
        if "academic_session_revision" in cleaned_settings:
            raise ValueError("Session revision is managed by the server.")
        year = cleaned_settings.pop("academic_year", None)
        if year is not None:
            year = academic_session.canonical(year)
    except ValueError as val_err:
        raise HTTPException(
            status_code=422,
            detail=str(val_err),
        ) from val_err

    # Errors occurring after validation are handled as server errors.
    try:
        with db_cursor(dictionary=True) as (cur, _):
            if year is not None:
                academic_session.change(cur, year, x_academic_session_revision)
            for k, v in cleaned_settings.items():
                cur.execute(
                    """
                    INSERT INTO school_settings (setting_key, setting_value)
                    VALUES (%s, %s)
                    ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)
                    """,
                    (k, v),
                )

        return {"message": "Settings saved successfully"}

    except HTTPException:
        raise

    except Exception:
        logger.exception("An internal error occurred")
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred.",
        )
