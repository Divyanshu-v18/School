"""Create a new local MySQL database from the consolidated dump's table definitions."""

import argparse
import sys
from getpass import getpass
from pathlib import Path
import re

import mysql.connector

SCHEMA = Path(__file__).with_name("FInal.sql")
TABLE = re.compile(
    r"^CREATE TABLE `(\w+)` \(\n(?:  [^;\n]+\n)+\) ENGINE=InnoDB [^;\n]+;",
    re.MULTILINE,
)
# These mysqldump records are never sent to MySQL.
IGNORED = re.compile(
    r"^(?:--|INSERT INTO `|DROP TABLE IF EXISTS `|LOCK TABLES `|UNLOCK TABLES;"
    r"|CREATE DATABASE |USE `|SET (?:@@|@)|/\*!\d+ (?:SET |ALTER TABLE `\w+` (?:EN|DIS)ABLE KEYS))",
    re.IGNORECASE,
)


def baseline_parts():
    source = SCHEMA.read_text(encoding="utf-8")
    base, marker, upgrade = source.partition("-- A21 staff identity upgrade\n")
    if not marker:
        raise ValueError("Missing consolidated staff schema definitions.")
    return base, upgrade


def ordered_definitions():
    base, upgrade = baseline_parts()
    source = base
    tables = {}
    for match in TABLE.finditer(source):
        name = match[1]
        if name in tables:
            raise ValueError(f"Duplicate definition for {name}")
        tables[name] = match[0]
    if not tables or any(
        line.strip() and not IGNORED.match(line)
        for line in TABLE.sub("", source).splitlines()
    ):
        raise ValueError("Unrecognized schema format. Review the dump before initializing.")
    staff_tables = {match[1]: match[0] for match in TABLE.finditer(upgrade)}
    if set(staff_tables) != {"staff_employees", "staff_attendance"} or tables.keys() & staff_tables.keys():
        raise ValueError("Invalid staff table definitions in the consolidated schema.")
    tables.update(staff_tables)
    ordered = {}
    while len(ordered) < len(tables):
        previous = len(ordered)
        for name, ddl in tables.items():
            dependencies = set(re.findall(r"REFERENCES `(\w+)`", ddl))
            if name not in ordered and dependencies - {name} <= ordered.keys():
                ordered[name] = ddl
        if len(ordered) == previous:
            raise ValueError("Unresolved foreign-key dependencies")
    return ordered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--socket", required=True, type=Path)
    parser.add_argument("--user", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--ask-password", action="store_true")
    args = parser.parse_args()
    if not args.socket.is_absolute() or not args.socket.is_socket():
        parser.error("Specify an existing absolute local MySQL socket path")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", args.database):
        parser.error("Use a simple database identifier of at most 64 characters")
    tables = ordered_definitions()
    with mysql.connector.connect(
        unix_socket=str(args.socket), user=args.user,
        password=getpass() if args.ask_password else "",
    ) as db, db.cursor() as cur:
        # Atomic name reservation. Existing databases, even empty ones, are refused.
        cur.execute(f"CREATE DATABASE `{args.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
        db.database = args.database
        for ddl in tables.values():
            cur.execute(ddl)
        # Fresh databases contain no legacy identities. Apply only the three
        # reviewed payroll references after all referenced tables exist.
        references = re.findall(
            r"^ALTER TABLE salary_(?:payments|staff_components|staff_payment_profiles) "
            r"ADD CONSTRAINT fk_salary_\w+ FOREIGN KEY \(staff_key\) "
            r"REFERENCES staff_employees\(staff_key\) ON DELETE RESTRICT;$",
            baseline_parts()[1], re.MULTILINE,
        )
        if len(references) != 3:
            raise ValueError("Incomplete payroll references in the consolidated schema.")
        for statement in references:
            cur.execute(statement)
        sys.path.insert(0, str(SCHEMA.parents[1] / "admin/backend"))
        from services.fee_defaults import startup_defaults
        startup_defaults(cur)
        db.commit()
        print(f"Initialized {args.database} with {len(tables)} tables.")


if __name__ == "__main__":
    main()
