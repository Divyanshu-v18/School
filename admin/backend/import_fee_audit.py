"""Import the retained legacy fee_audit_logs JSON on an explicit owner command."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from zoneinfo import ZoneInfo

from database import DB_NAME, db_cursor


def historical_utc(raw, zone):
    # A date without a recorded time, an ambiguous local time, or a nonexistent
    # wall-clock time has no unique instant. Preserve the source in legacy_record.
    if not isinstance(raw, str) or len(raw) < 19:
        return None
    try:
        value = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if value.tzinfo is None:
        if zone is None:
            return None
        candidates = set()
        for fold in (0, 1):
            instant = value.replace(tzinfo=zone, fold=fold).astimezone(timezone.utc)
            if instant.astimezone(zone).replace(tzinfo=None) == value:
                candidates.add(instant)
        if len(candidates) != 1:
            return None
        value = candidates.pop()
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def import_history(cur, zone=None):
    cur.execute("SELECT setting_value FROM school_settings WHERE setting_key='fee_audit_logs' FOR UPDATE")
    source = cur.fetchone()
    if source is None:
        return 0, 0
    entries = json.loads(source["setting_value"])
    if not isinstance(entries, list):
        raise ValueError("Expected a legacy audit array; source left unchanged.")
    counts = Counter()
    inserted = 0
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Invalid legacy audit entry; review source before import.")
        raw = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        counts[raw] += 1
        key = hashlib.sha256(f"{counts[raw]}:{raw}".encode()).hexdigest()
        cur.execute("SELECT audit_id FROM fee_audit_logs WHERE legacy_key=%s", (key,))
        if cur.fetchone():
            continue
        details = entry.get("details") or {}
        action = entry.get("action") or "UNKNOWN_LEGACY_ACTION"
        entity = entry.get("entity_id")
        payment = details.get("payment_id")
        if payment is None and action in ("RECORD_PAYMENT","REVERSE_TRANSACTION","REVERT_TO_PENDING"):
            payment = entity
        cur.execute("""INSERT INTO fee_audit_logs
            (legacy_key,legacy_record,event_utc,action,entity_id,actor_name,actor_id,actor_role,
             student_id,payment_id,academic_year,reason)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (key,raw,historical_utc(entry.get("timestamp"),zone),action,entity,entry.get("actor"),
             entry.get("actor_id"),entry.get("actor_role"),details.get("student_id"),payment,
             details.get("academic_year"),details.get("reason")))
        inserted += 1
    return len(entries), inserted


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--legacy-timezone", type=ZoneInfo, help="Verified timezone of the historical server")
    args = parser.parse_args()
    if args.database != DB_NAME:
        parser.error("Confirm the configured database name.")
    with db_cursor(dictionary=True) as (cur, _):
        total, imported = import_history(cur, args.legacy_timezone)
    print(f"Read {total} historical events; inserted {imported}.")
