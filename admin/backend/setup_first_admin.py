"""Explicit operator command to create the first administrator on a new school database."""
from getpass import GetPassWarning, getpass
import hashlib
import sys
import warnings

from mysql.connector import Error, IntegrityError
from pydantic import ValidationError

from database import DB_HOST, DB_PORT, DB_NAME, db_cursor
from routers.auth import UserCreate, insert_account


class SetupRefused(Exception):
    """An operator precondition was not met."""


def create_first_admin(target: str, username: str, password: str, display_name: str):
    if target != f"{DB_HOST}:{DB_PORT}/{DB_NAME}":
        raise SetupRefused("Database confirmation did not match.")
    try:
        account = UserCreate(username=username, password=password, display_name=display_name, role="admin")
    except ValidationError:
        raise SetupRefused("Account details failed the account creation policy (password length 12–512).") from None

    # Bound the lock name to MySQL's 64-character limit. It is scoped to this server/schema.
    lock = hashlib.sha256(("school:first-admin:" + DB_NAME).encode()).hexdigest()
    with db_cursor(autocommit=False) as (cur, conn):
        cur.execute("SELECT DATABASE()")
        if cur.fetchone()[0] != DB_NAME:
            raise SetupRefused("Connected database did not match.")
        cur.execute("SELECT GET_LOCK(%s, 5)", (lock,))
        if cur.fetchone()[0] != 1:
            raise SetupRefused("Could not acquire the first-admin setup lock.")
        try:
            cur.execute("SELECT user_id FROM app_users WHERE role='admin' LIMIT 1 FOR UPDATE")
            if cur.fetchone():
                raise SetupRefused("An administrator already exists, including disabled accounts.")
            insert_account(cur, account)
            conn.commit()
        except IntegrityError as exc:
            if exc.errno == 1062:
                raise SetupRefused("Username already in use.") from None
            raise
        finally:
            cur.execute("SELECT RELEASE_LOCK(%s)", (lock,))
            cur.fetchone()


def main():
    if not sys.stdin.isatty():
        raise SetupRefused("Use an interactive terminal with hidden password input.")
    target = f"{DB_HOST}:{DB_PORT}/{DB_NAME}"
    print(f"Configured database: {target}")
    confirmed = input("Retype the complete target to confirm: ")
    if confirmed != target:
        raise SetupRefused("Database confirmation did not match.")
    username = input("Administrator username: ")
    display_name = input("Display name: ")
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        password = getpass("New administrator password: ")
        if password != getpass("Repeat password: "):
            raise SetupRefused("Passwords did not match.")
    create_first_admin(confirmed, username, password, display_name)
    print("First administrator created.")


if __name__ == "__main__":
    try:
        main()
    except SetupRefused as exc:
        sys.exit(str(exc))
    except (EOFError, KeyboardInterrupt, GetPassWarning):
        sys.exit("Setup cancelled or hidden input unavailable.")
    except Error:
        sys.exit("Database setup failed. Verify the database connection, schema and permissions.")
