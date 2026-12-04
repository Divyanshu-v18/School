"""Run with the backend interpreter and a disposable, local root MySQL socket."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import secrets
import subprocess
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient
from mysql.connector import pooling


def run(socket):
    root = Path(__file__).resolve().parents[1]
    name = "auth_qa_" + secrets.token_hex(6)
    subprocess.run([sys.executable, str(root / "Database/initialize.py"), "--socket",
                    str(socket), "--database", name, "--user", "root"], check=True)
    origin = "http://127.0.0.1:5500"
    os.environ.update(DB_HOST="127.0.0.1", DB_PORT="1", DB_USER="root", DB_PASSWORD="fixture",
                      DB_NAME=name, SESSION_COOKIE_SECURE="false", CORS_ALLOWED_ORIGINS=origin)
    for key in ("ADMIN_USERNAME", "ADMIN_PASSWORD"):
        os.environ.pop(key, None)
    sys.path.insert(0, str(root / "admin/backend"))
    with patch("dotenv.load_dotenv", return_value=False):
        import database
        import main
        import setup_first_admin as setup
        from routers import auth
    database._POOL = pooling.MySQLConnectionPool(pool_name="authqa", unix_socket=str(socket),
                                                 user="root", database=name)

    def sql(statement, args=()):
        with database.db_cursor() as (cur, _):
            cur.execute(statement, args)
            return cur.fetchall() if cur.with_rows else None

    def accounts():
        return sql("SELECT user_id,username,password_hash,role,is_active FROM app_users ORDER BY user_id")

    def server():
        auth._SESSION_CACHE.clear()
        return TestClient(main.app, headers={"Origin": origin})

    target = f"127.0.0.1:1/{name}"
    username, password = "first@example.invalid", secrets.token_urlsafe()
    with server():
        assert not accounts()
    for db, pw in [(target + "_wrong", password), (target, "short")]:
        try:
            setup.create_first_admin(db, username, pw, "First")
        except setup.SetupRefused:
            pass
        else:
            raise AssertionError("Expected setup refusal")
    assert not accounts()

    # Exercise the operator command including target and both password prompts.
    with patch("sys.stdin.isatty", return_value=True), patch("builtins.input", side_effect=[
            target, username, "First administrator"]), patch.object(setup, "getpass", return_value=password):
        setup.main()
    assert len(accounts()) == 1
    login = {"username": username, "password": password, "role": "admin"}
    member = dict(username="member@example.invalid", password=secrets.token_urlsafe(),
                  display_name="Member", role="teacher")
    with server() as client:
        assert client.post("/api/auth/users", json=member).status_code == 401
        assert client.post("/api/auth/login", json=login).status_code == 200
        cookie = client.cookies.get(auth.SESSION_COOKIE_NAME)
        assert client.post("/api/auth/users", json=member).status_code == 200
    snapshot = accounts()
    sessions = sql("SELECT token_hash,expires_at FROM app_sessions")
    os.environ.update(ADMIN_USERNAME="retired@example.invalid", ADMIN_PASSWORD=secrets.token_urlsafe())
    with server() as client:
        assert accounts() == snapshot and sql("SELECT token_hash,expires_at FROM app_sessions") == sessions
        client.cookies.set(auth.SESSION_COOKIE_NAME, cookie)
        assert client.get("/api/auth/verify").status_code == 200
        assert client.post("/api/auth/logout").status_code == 200
        client.cookies.clear()
        assert client.post("/api/auth/login", json=member).status_code == 200
        assert client.post("/api/auth/users", json=member | {"role":"admin"}).status_code == 403
    sql("UPDATE app_users SET is_active=0 WHERE role='admin'")
    disabled = accounts()
    with server() as client:
        assert accounts() == disabled
        assert client.post("/api/auth/login", json=login).status_code == 401
    try:
        setup.create_first_admin(target, "another@example.invalid", password, "Another")
    except setup.SetupRefused:
        pass
    else:
        raise AssertionError("Disabled administrator must count")
    sql("DELETE FROM app_users WHERE role='admin'")
    os.environ["ADMIN_USERNAME"] = username
    with server():
        assert len(accounts()) == 1 and accounts()[0][3] == "teacher"

    def attempt(i):
        try:
            setup.create_first_admin(target, f"first{i}@example.invalid", password, "First")
            return True
        except setup.SetupRefused:
            return False
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, (1, 2))) == [False, True]
    assert sql("SELECT COUNT(*) FROM app_users WHERE role='admin'") == [(1,)]
    print("PASS startup, restarts, explicit setup, concurrency, login, sessions, disabled/deleted accounts and role checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--socket", type=Path, required=True)
    run(parser.parse_args().socket.resolve(strict=True))
