"""Append financial evidence on the caller's transaction."""
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def append(cur, actor, action, entity_id, *, student_id=None, payment_id=None,
           year=None, previous=None, updated=None, reason=None):
    cur.execute("""INSERT INTO fee_audit_logs
        (event_utc,action,entity_id,actor_id,actor_name,actor_role,student_id,
         payment_id,academic_year,previous_values,updated_values,reason)
        VALUES (UTC_TIMESTAMP(6),%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
        (action, entity_id, actor.get("id"), actor.get("username"), actor.get("role"),
         student_id, payment_id, year, json.dumps(previous, default=str) if previous is not None else None,
         json.dumps(updated, default=str) if updated is not None else None, reason))


def clocks(value):
    if value is None:
        return None, None
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    utc = value.replace(tzinfo=timezone.utc)
    return utc.isoformat(timespec="microseconds"), utc.astimezone(IST).strftime("%Y-%m-%d %H:%M:%S.%f IST")
