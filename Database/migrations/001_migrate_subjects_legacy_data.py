#!/usr/bin/env python3
"""
Migration 001 Data Script: Collapse duplicated legacy subject rows into
global `subjects` and per-class `class_subjects` rows.

Prerequisites:
    Run `Database/migrations/001_refactor_subjects_two_table_up.sql` first so that
    `subjects_legacy`, `classes`, `subjects`, and `class_subjects` exist.

Safety:
    - Never modifies or deletes `subjects_legacy` (old data stays intact).
    - Runs inside a single database transaction (rolls back on error or --dry-run).
    - Idempotent: safe to re-run without duplicating `subjects` or `class_subjects`.

Usage:
    python Database/migrations/001_migrate_subjects_legacy_data.py --dry-run
    python Database/migrations/001_migrate_subjects_legacy_data.py
"""

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BACKEND_DIR = Path(__file__).resolve().parents[2] / "admin" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def normalize_subject_name(name: str) -> str:
    """Return lowercase, trimmed, space-collapsed subject name."""
    return " ".join(name.strip().lower().split())


def _derive_base_code(legacy_codes: List[str], clean_name: str) -> str:
    """
    Derive a clean school-wide subject code from legacy codes (e.g. MATH-C9 -> MATH)
    or fall back to the first 4 letters of the subject name.
    """
    for raw_code in legacy_codes:
        if not raw_code or not raw_code.strip():
            continue
        candidate = raw_code.strip().upper()
        # Strip trailing class suffixes like -C9, -C10, _C9, -9, -10, -NUR, -LKG, -UKG, -KIDSCARE
        stripped = re.sub(r"[-_](?:C(?:[A-Za-z0-9]+)?|\d+|KIDSCARE|NUR|LKG|UKG)$", "", candidate)
        stripped = re.sub(r"[^A-Za-z0-9]", "", stripped)
        if len(stripped) >= 2:
            return stripped[:20]

    letters_only = re.sub(r"[^A-Za-z]", "", clean_name).upper()
    if len(letters_only) < 2:
        letters_only = re.sub(r"[^A-Za-z0-9]", "", clean_name).upper() or "SUBJ"
    return letters_only[:4] if len(letters_only) >= 4 else letters_only


def _ensure_unique_code(cur, base: str, used_codes: set) -> str:
    """Return `base` if unused in `subjects`, otherwise append 2, 3, ..."""
    if base not in used_codes:
        used_codes.add(base)
        return base

    suffix = 2
    while True:
        candidate = f"{base[: 20 - len(str(suffix))]}{suffix}"
        if candidate not in used_codes:
            used_codes.add(candidate)
            return candidate
        suffix += 1


def _resolve_or_create_class_id(cur, raw_class_name: Optional[str], class_lookup: Dict[str, int]) -> Tuple[Optional[int], bool]:
    """
    Match a legacy `class_name` to `classes.id`, creating a class row if missing.
    Returns (class_id, created_new_class).
    """
    if not raw_class_name or not raw_class_name.strip():
        return None, False

    trimmed = " ".join(raw_class_name.strip().split())
    lowered = trimmed.lower()
    if lowered in class_lookup:
        return class_lookup[lowered], False

    # Try stripping leading "class " (e.g. "Class 9" -> "9")
    no_prefix = re.sub(r"^class\s+", "", lowered).strip()
    if no_prefix in class_lookup:
        return class_lookup[no_prefix], False

    # Create missing class so no legacy row is lost
    canonical_name = re.sub(r"^class\s+", "", trimmed, flags=re.IGNORECASE).strip() or trimmed
    display_name = f"Class {canonical_name}" if canonical_name.isdigit() else canonical_name
    cur.execute(
        "INSERT INTO classes (name, display_name, sort_order) VALUES (%s, %s, %s)",
        (canonical_name[:20], display_name[:40], 100),
    )
    new_id = cur.lastrowid
    class_lookup[canonical_name.lower()] = new_id
    class_lookup[display_name.lower()] = new_id
    class_lookup[lowered] = new_id
    return new_id, True


def migrate_subjects_legacy(cur) -> Dict[str, Any]:
    """
    Collapse rows from `subjects_legacy` into `subjects` and `class_subjects`.
    Operates on an open cursor inside the caller's transaction.
    Never modifies or deletes `subjects_legacy`.
    """
    cur.execute(
        """
        SELECT subject_id, subject_name, subject_code, class_name, description
        FROM subjects_legacy
        ORDER BY subject_id ASC
        """
    )
    legacy_rows = cur.fetchall()

    # Load existing classes
    cur.execute("SELECT id, name, display_name FROM classes")
    class_lookup: Dict[str, int] = {}
    for row in cur.fetchall():
        cid = row["id"] if isinstance(row, dict) else row[0]
        cname = row["name"] if isinstance(row, dict) else row[1]
        dname = row["display_name"] if isinstance(row, dict) else row[2]
        if cname:
            class_lookup[cname.strip().lower()] = cid
        if dname:
            class_lookup[dname.strip().lower()] = cid

    # Load existing global subjects for idempotency
    cur.execute("SELECT id, normalized_name, code FROM subjects")
    existing_subjects: Dict[str, int] = {}
    used_codes = set()
    for row in cur.fetchall():
        sid = row["id"] if isinstance(row, dict) else row[0]
        nname = row["normalized_name"] if isinstance(row, dict) else row[1]
        code = row["code"] if isinstance(row, dict) else row[2]
        existing_subjects[nname] = sid
        used_codes.add(code)

    # Load existing class_subjects pairs for idempotency
    cur.execute("SELECT class_id, subject_id FROM class_subjects")
    existing_pairs = {
        (row["class_id"], row["subject_id"]) if isinstance(row, dict) else (row[0], row[1])
        for row in cur.fetchall()
    }

    # Group legacy rows by normalized subject name
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for row in legacy_rows:
        if isinstance(row, dict):
            item = row
        else:
            item = {
                "subject_id": row[0],
                "subject_name": row[1],
                "subject_code": row[2],
                "class_name": row[3],
                "description": row[4],
            }
        clean_name = " ".join((item["subject_name"] or "").strip().split())
        if not clean_name:
            continue
        norm_name = normalize_subject_name(clean_name)
        grouped.setdefault(norm_name, []).append(item)

    subjects_created = 0
    subjects_reused = 0
    classes_created = 0
    assignments_created = 0
    assignments_skipped_duplicate = 0
    rows_skipped_no_class = 0

    for norm_name, items in grouped.items():
        if norm_name in existing_subjects:
            subject_id = existing_subjects[norm_name]
            subjects_reused += 1
        else:
            clean_name = " ".join(items[0]["subject_name"].strip().split())
            description = next(
                (
                    i["description"].strip()
                    for i in items
                    if i.get("description") and i["description"].strip()
                ),
                None,
            )
            base_code = _derive_base_code([i.get("subject_code") or "" for i in items], clean_name)
            code = _ensure_unique_code(cur, base_code, used_codes)
            cur.execute(
                """
                INSERT INTO subjects (name, normalized_name, code, description)
                VALUES (%s, %s, %s, %s)
                """,
                (clean_name, norm_name, code, description),
            )
            subject_id = cur.lastrowid
            existing_subjects[norm_name] = subject_id
            subjects_created += 1

        for item in items:
            class_id, created_cls = _resolve_or_create_class_id(cur, item.get("class_name"), class_lookup)
            if created_cls:
                classes_created += 1
            if class_id is None:
                rows_skipped_no_class += 1
                continue

            pair = (class_id, subject_id)
            if pair in existing_pairs:
                assignments_skipped_duplicate += 1
                continue

            cur.execute(
                """
                INSERT INTO class_subjects (class_id, subject_id, teacher_id, periods_per_week, notes)
                VALUES (%s, %s, NULL, NULL, NULL)
                """,
                (class_id, subject_id),
            )
            existing_pairs.add(pair)
            assignments_created += 1

    return {
        "legacy_rows_read": len(legacy_rows),
        "subjects_created": subjects_created,
        "subjects_reused": subjects_reused,
        "classes_created": classes_created,
        "class_subjects_created": assignments_created,
        "class_subjects_skipped_duplicate": assignments_skipped_duplicate,
        "rows_skipped_no_class": rows_skipped_no_class,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Collapse duplicated rows in subjects_legacy into subjects and class_subjects."
    )
    parser.add_argument(
        "--database",
        default="school_management",
        help="Target database name (default: school_management).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run migration inside a transaction and roll back without saving changes.",
    )
    args = parser.parse_args()

    from database import db_cursor  # noqa: E402

    with db_cursor(database=args.database, dictionary=True, autocommit=False) as (cur, conn):
        cur.execute("SHOW TABLES LIKE 'subjects_legacy'")
        if not cur.fetchone():
            print(
                "ERROR: Table `subjects_legacy` does not exist. "
                "Run Database/migrations/001_refactor_subjects_two_table_up.sql first.",
                file=sys.stderr,
            )
            return 1

        summary = migrate_subjects_legacy(cur)

        if args.dry_run:
            conn.rollback()
            print("[DRY RUN] Rolled back all changes. Summary:")
        else:
            conn.commit()
            print("Migration committed successfully. Summary:")

        for key, value in summary.items():
            print(f"  {key}: {value}")
        print("  subjects_legacy: preserved untouched")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
