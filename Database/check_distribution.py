"""Check the Git index, including staged versions of the baseline and template."""
import os
from pathlib import PurePosixPath
import re
import subprocess
import sys

from initialize import ordered_definitions

BASELINE = "Database/FInal.sql"
EXAMPLE = "admin/backend/.envExample"


def staged(path):
    return subprocess.check_output(["git", "show", ":" + path]).decode("utf-8")


def check():
    paths = {os.fsdecode(p) for p in subprocess.check_output(["git", "ls-files", "-z"]).split(b"\0") if p}
    if not {BASELINE, EXAMPLE} <= paths:
        raise ValueError("Missing schema or environment template.")
    for path in paths - {BASELINE, EXAMPLE}:
        file = PurePosixPath(path.lower())
        if (file.name == ".env" or file.name.startswith(".env.") or file.name.endswith(".env")
                or {"backup", "backups"}.intersection(file.parts)
                or re.search(r"\.(sql|dump|bak|backup|sqlite3?)(\.|$)", file.name)):
            raise ValueError("A private configuration, backup or additional SQL file is staged.")
    for line in staged(EXAMPLE).splitlines():
        if line.strip() and not line.startswith("#") and not re.fullmatch(r"[A-Z][A-Z0-9_]*=", line):
            raise ValueError("Example configuration assignments must have empty values.")
    ordered_definitions(staged(BASELINE))


if __name__ == "__main__":
    try:
        check()
    except (ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Distribution check failed: {exc}")
    print("Distribution check passed.")
