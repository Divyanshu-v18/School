"""Per-school, per-year system categories in the existing fee-head JSON."""

import json
from datetime import datetime
from zoneinfo import ZoneInfo

DEFAULTS = {
    "MONTHLY_FEE": ("Monthly Fee", "monthly"),
    "ADVANCE_PAYMENT": ("Advance Payment", "one_time"),
}


def current_year():
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    start = today.year - (today.month < 4)
    return f"{start}-{start+1}"


def initialize_heads(cur, year):
    key = f"fee_heads:{year}"
    cur.execute(
        "INSERT INTO school_settings(setting_key,setting_value) VALUES (%s,'[]') ON DUPLICATE KEY UPDATE setting_key=VALUES(setting_key)",
        (key,),
    )
    cur.execute(
        "SELECT setting_value FROM school_settings WHERE setting_key=%s FOR UPDATE",
        (key,),
    )
    row = cur.fetchone()
    heads = json.loads(row["setting_value"] if isinstance(row, dict) else row[0])
    changed = False
    for code, (name, frequency) in DEFAULTS.items():
        matches = [h for h in heads if h.get("system_code") == code]
        if len(matches) > 1:
            raise ValueError("Duplicate system fee category; review fee-head mapping")
        if matches:
            if matches[0].get("frequency") != frequency or not matches[0].get(
                "is_active", True
            ):
                raise ValueError("Invalid protected fee head configuration")
            continue
        if code == "MONTHLY_FEE" and any(
            h["frequency"] == "monthly" and h.get("is_active", True) for h in heads
        ):
            raise ValueError(
                "Existing monthly heads require owner mapping before initialization"
            )
        if any(h["name"].casefold() == name.casefold() for h in heads):
            raise ValueError(
                "System fee name conflicts with an existing head; review mapping"
            )
        heads.append(
            dict(
                head_id=max((h["head_id"] for h in heads), default=0) + 1,
                name=name,
                system_code=code,
                frequency=frequency,
                is_active=True,
                due_day=5 if code == "MONTHLY_FEE" else None,
                late_fee=None,
                description=None,
            )
        )
        changed = True
    if changed:
        cur.execute(
            "UPDATE school_settings SET setting_value=%s WHERE setting_key=%s",
            (json.dumps(heads), key),
        )
    return heads


def startup_defaults(cur):
    for query in (
        "SELECT audit_id,event_utc,legacy_key FROM fee_audit_logs LIMIT 0",
        "SELECT allocation_id,before_credit,processed_at FROM fee_allocations LIMIT 0",
        "SELECT payment_id,request_key,request_fingerprint FROM fee_receipt_sources LIMIT 0",
        "SELECT obligation_id,deadline,principal FROM fee_obligations LIMIT 0",
    ):
        cur.execute(query)
        cur.fetchall()
    cur.execute("""SELECT column_name AS name FROM information_schema.statistics
                   WHERE table_schema=DATABASE() AND table_name='fee_receipt_sources'
                     AND index_name='uq_fee_collection_retry' AND non_unique=0
                   ORDER BY seq_in_index""")
    columns = [row["name"] if isinstance(row, dict) else row[0] for row in cur.fetchall()]
    if columns != ["request_key"]:
        raise ValueError("Apply the A06 payment key constraint before accepting collections.")
    cur.execute(
        "SELECT setting_value FROM school_settings WHERE setting_key='fee_heads'"
    )
    if cur.fetchone():
        raise ValueError(
            "Legacy shared fee-head settings require owner mapping before cutover"
        )
    year = int(current_year()[:4])
    years = {f"{start}-{start+1}" for start in range(year - 1, year + 2)}
    cur.execute(
        "SELECT setting_key FROM school_settings WHERE setting_key LIKE 'fee_heads:%'"
    )
    for row in cur.fetchall():
        key = row["setting_key"] if isinstance(row, dict) else row[0]
        years.add(key.split(":", 1)[1])
    for academic_year in sorted(years):
        initialize_heads(cur, academic_year)
