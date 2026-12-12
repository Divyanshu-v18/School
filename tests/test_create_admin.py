"""Provisioning checks using a disposable SQLite account database."""
import sqlite3
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
import mysql.connector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'admin/backend'))
import create_admin as command
from routers.auth import _verify_password


@pytest.fixture
def isolated(monkeypatch):
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE app_users(user_id INTEGER PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT, role TEXT, display_name TEXT)')

    class Cursor:
        def execute(self, sql, args=()):
            self.identity = sql == 'SELECT DATABASE()'
            if self.identity:
                return
            try:
                self.result = db.execute(sql.replace('%s', '?'), args)
            except sqlite3.IntegrityError:
                raise mysql.connector.IntegrityError(errno=1062) from None

        def fetchone(self):
            return ('isolated',) if self.identity else self.result.fetchone()

        @property
        def lastrowid(self):
            return self.result.lastrowid

        def close(self):
            pass

    connection = Mock()
    connection.cursor.side_effect = Cursor
    connection.commit.side_effect = db.commit
    connection.rollback.side_effect = db.rollback
    connect = Mock(return_value=connection)
    monkeypatch.setattr(command.mysql.connector, 'connect', connect)
    yield db, connect, connection
    db.close()


CONFIG = dict(host='127.0.0.1', port=1, database='isolated', user='fixture', password='synthetic', autocommit=False)


def create(name='AdminOne', confirmation=None):
    command.create_administrator(CONFIG, confirmation or command.target_name(CONFIG),
                                 name, 'Synthetic Admin', 'SyntheticPassword123!')


def test_multiple_admins_and_duplicate_rollback(isolated):
    db, connect, conn = isolated
    create(); create('AdminTwo')
    rows = db.execute('SELECT username,password_hash,role FROM app_users ORDER BY user_id').fetchall()
    assert [r[0] for r in rows] == ['adminone', 'admintwo']
    assert all(r[2] == 'admin' and _verify_password('SyntheticPassword123!', r[1]) for r in rows)
    with pytest.raises(command.ProvisioningRefused, match='already exists'):
        create('ADMINONE')
    assert db.execute('SELECT COUNT(*) FROM app_users').fetchone()[0] == 2
    assert conn.commit.call_count == 2 and conn.rollback.call_count == 1
    assert conn.close.call_count == 3


def test_confirmation_and_validation_before_connection(isolated):
    db, connect, conn = isolated
    with pytest.raises(command.ProvisioningRefused): create(confirmation='wrong')
    with pytest.raises(command.ProvisioningRefused): create(name='<invalid>')
    connect.assert_not_called()


def test_hosted_tls_and_no_fallback(tmp_path):
    ca = tmp_path / 'ca.pem'; ca.write_text('test configuration only')
    values = {f'TIDB_DB_{k}': v for k, v in dict(HOST='example.tidbcloud.com', PORT='4000',
              NAME='isolated', USER='fixture', PASSWORD='synthetic', SSL_CA=str(ca)).items()}
    config = command.configuration('tidb', values)
    assert config['ssl_verify_cert'] and config['ssl_verify_identity'] and not config['ssl_disabled']
    with pytest.raises(command.ProvisioningRefused): command.configuration('local', values)
    with pytest.raises(command.ProvisioningRefused): command.configuration('tidb', {})
    values['TIDB_DB_HOST'] = 'localhost'
    with pytest.raises(command.ProvisioningRefused): command.configuration('tidb', values)


def test_wrong_database_rolls_back(isolated):
    db, connect, conn = isolated
    config = CONFIG | {'database': 'wrong'}
    with pytest.raises(command.ProvisioningRefused, match='Connected database'):
        command.create_administrator(config, command.target_name(config), 'Admin', 'Admin', 'SyntheticPassword123!')
    conn.commit.assert_not_called(); conn.rollback.assert_called_once()
    assert db.execute('SELECT COUNT(*) FROM app_users').fetchone()[0] == 0


def test_password_mismatch_never_connects(isolated, monkeypatch):
    monkeypatch.setattr(command.sys.stdin, 'isatty', lambda: True)
    monkeypatch.setattr(command, 'configuration', lambda *args: CONFIG)
    answers = iter(['local', command.target_name(CONFIG), 'Admin', 'Admin'])
    monkeypatch.setattr('builtins.input', lambda _: next(answers))
    passwords = iter(['SyntheticPassword123!', 'different'])
    monkeypatch.setattr(command, 'getpass', lambda _: next(passwords))
    with pytest.raises(command.ProvisioningRefused, match='Passwords did not match'):
        command.main()
    isolated[1].assert_not_called()
