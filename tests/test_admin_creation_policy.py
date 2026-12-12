"""HTTP authentication and account policy against a disposable SQLite database."""
import sys
import sqlite3
from pathlib import Path
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'admin/backend'))
import main
from routers import auth


@pytest.fixture
def accounts(monkeypatch):
    db = sqlite3.connect(':memory:', check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript('''
        CREATE TABLE app_users(user_id INTEGER PRIMARY KEY, username TEXT UNIQUE,
          password_hash TEXT, role TEXT, display_name TEXT, is_active INTEGER DEFAULT 1);
        CREATE TABLE app_sessions(session_id INTEGER PRIMARY KEY, user_id INTEGER,
          token_hash TEXT UNIQUE, expires_at TEXT);
        CREATE TABLE app_login_attempts(user_id INTEGER PRIMARY KEY,
          failed_attempts INTEGER DEFAULT 0, locked_until TEXT, last_failed_at TEXT);
        CREATE TABLE login_attempt_logs(user_id INTEGER, attempted_username TEXT,
          attempted_at TEXT, ip_address TEXT, operating_system TEXT, browser TEXT,
          device TEXT, status TEXT, failed_attempts INTEGER, lock_seconds INTEGER,
          locked_until TEXT);
    ''')

    class Cursor:
        def __init__(self):
            self.cursor = db.cursor()

        def execute(self, sql, args=()):
            sql = sql.replace('%s', '?').replace(' FOR UPDATE', '')
            sql = sql.replace('UTC_TIMESTAMP(6)', 'CURRENT_TIMESTAMP')
            sql = sql.replace('UTC_TIMESTAMP()', 'CURRENT_TIMESTAMP')
            sql = sql.replace('ON DUPLICATE KEY UPDATE user_id = user_id',
                              'ON CONFLICT(user_id) DO NOTHING')
            self.cursor.execute(sql, args)

        def fetchone(self):
            row = self.cursor.fetchone()
            return dict(row) if row else None

        @property
        def lastrowid(self):
            return self.cursor.lastrowid

    @contextmanager
    def scope(**kwargs):
        cursor = Cursor()
        try:
            yield cursor, db
            if kwargs.get('autocommit', True):
                db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            cursor.cursor.close()

    monkeypatch.setattr(auth, 'db_cursor', scope)
    monkeypatch.setattr(auth, 'SESSION_COOKIE_SECURE', False)
    monkeypatch.setattr(auth, '_SESSION_CACHE', {})
    monkeypatch.setattr(main, 'get_allowed_origins', lambda: ['http://localhost:5500'])
    for role in ('admin', 'teacher', 'staff'):
        db.execute('INSERT INTO app_users(username,password_hash,role,display_name) VALUES (?,?,?,?)',
                   (role, auth._hash_password('SyntheticPassword123!'), role, role))
    db.commit()
    # No context entry: production lifespan reconciliation must never run here.
    client = TestClient(main.app, headers={'Origin': 'http://localhost:5500'})
    yield client, db
    client.close()
    db.close()


def login(client, role):
    response = client.post('/api/auth/login', json={
        'username': role, 'password': 'SyntheticPassword123!', 'role': role})
    assert response.status_code == 200
    assert response.json()['user']['role'] == role
    assert client.get('/api/auth/verify').status_code == 200


def payload(role):
    return dict(username='new-user', password='AnotherSynthetic123!',
                display_name='Synthetic user', role=role)


@pytest.mark.parametrize('role', ['admin', 'ADMIN', 'Admin', ' admin ', 'AdMiN'])
def test_admin_creation_rejected(accounts, role):
    client, db = accounts
    login(client, 'admin')
    assert client.post('/api/auth/users', json=payload(role)).status_code == 403
    assert db.execute('SELECT COUNT(*) FROM app_users').fetchone()[0] == 3


@pytest.mark.parametrize('role', ['teacher', 'staff'])
def test_non_admin_cannot_create_admin(accounts, role):
    client, db = accounts
    login(client, role)
    assert client.post('/api/auth/users', json=payload('admin')).status_code == 403
    assert db.execute('SELECT COUNT(*) FROM app_users').fetchone()[0] == 3


def test_unauthenticated_creation_rejected(accounts):
    client, db = accounts
    assert client.post('/api/auth/users', json=payload('admin')).status_code == 401
    assert db.execute('SELECT COUNT(*) FROM app_users').fetchone()[0] == 3


@pytest.mark.parametrize('role', ['teacher', 'staff'])
def test_admin_can_create_non_admin(accounts, role):
    client, db = accounts
    login(client, 'admin')
    response = client.post('/api/auth/users', json=payload(role))
    assert response.status_code == 200
    row = db.execute("SELECT * FROM app_users WHERE username='new-user'").fetchone()
    assert row['role'] == role and row['is_active'] == 1
    assert auth._verify_password('AnotherSynthetic123!', row['password_hash'])


@pytest.mark.parametrize('role', ['admin\u200b', 'administrator', 'admin,teacher', 1, ['admin']])
def test_invalid_roles_rejected(accounts, role):
    client, db = accounts
    login(client, 'admin')
    assert client.post('/api/auth/users', json=payload(role)).status_code == 422
    assert db.execute('SELECT COUNT(*) FROM app_users').fetchone()[0] == 3


def test_no_role_edit_api_or_extra_fields(accounts):
    client, db = accounts
    login(client, 'admin')
    for method in ('put', 'patch'):
        for path in ('/api/auth/users', '/api/auth/users/2'):
            assert getattr(client, method)(path, json={'role': 'admin'}).status_code in (404, 405)
    assert client.post('/api/auth/users', json=payload('teacher') | {'is_admin': True}).status_code == 422
    assert db.execute("SELECT COUNT(*) FROM app_users WHERE role='admin'").fetchone()[0] == 1
