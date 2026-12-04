"""Create a new local MySQL database from the schema-only baseline."""

import argparse
import sys
from getpass import getpass
from pathlib import Path
import re


SCHEMA = Path(__file__).with_name("FInal.sql")
# Accept only the SHOW CREATE TABLE format used by the distributable baseline.
TABLE = re.compile(
    r"CREATE TABLE `(\w+)` \(\n"
    r"(?:  (?:`\w+` |PRIMARY KEY |UNIQUE KEY |KEY |CONSTRAINT `)[^;\n]+\n)+"
    r"\) ENGINE=InnoDB DEFAULT CHARSET=\w+(?: COLLATE=\w+)?;"
)


def ordered_definitions(source=None):
    if source is None:
        source = SCHEMA.read_text(encoding="utf-8")
    if any(marker in source for marker in ("/*", "--", "#")):
        raise ValueError("Comments and executable dump directives are not permitted.")
    tables = {}
    for statement in source.strip().split(";"):
        if not statement.strip():
            continue
        ddl = statement.strip() + ";"
        match = TABLE.fullmatch(ddl)
        if not match or match[1] in tables:
            raise ValueError("Expected unique CREATE TABLE definitions only.")
        tables[match[1]] = ddl
    if not tables:
        raise ValueError("Empty school schema.")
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
    import mysql.connector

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
        sys.path.insert(0, str(SCHEMA.parents[1] / "admin/backend"))
        from services.fee_defaults import startup_defaults
        startup_defaults(cur)
        db.commit()
        print(f"Initialized {args.database} with {len(tables)} tables.")


if __name__ == "__main__":
    main()
