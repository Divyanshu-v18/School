"""Interactive administrator provisioning; never exposed as an HTTP endpoint.

Local: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD.
Hosted: TIDB_DB_HOST, TIDB_DB_PORT, TIDB_DB_NAME, TIDB_DB_USER,
TIDB_DB_PASSWORD, TIDB_DB_SSL_CA (existing CA certificate file).
Values may be supplied in the process environment or the adjacent .env.
"""
import os
from pathlib import Path
import sys
import warnings
from getpass import GetPassWarning, getpass

import mysql.connector
from dotenv import dotenv_values
from pydantic import ValidationError


class ProvisioningRefused(Exception):
    pass


def configuration(choice, values):
    if choice not in {'local', 'tidb'}:
        raise ProvisioningRefused('Select local or tidb explicitly.')
    prefix = 'TIDB_DB_' if choice == 'tidb' else 'DB_'
    required = ('HOST', 'PORT', 'NAME', 'USER', 'PASSWORD')
    if any(not str(values.get(prefix + key) or '').strip() for key in required):
        raise ProvisioningRefused('Missing required configuration for the selected environment.')
    host = values[prefix + 'HOST'].strip()
    name = values[prefix + 'NAME'].strip()
    if any(ch in host + name for ch in '\r\n\t\x1b') or any(ch in host for ch in '/@'):
        raise ProvisioningRefused('Invalid database target configuration.')
    try:
        port = int(values[prefix + 'PORT'])
    except ValueError:
        raise ProvisioningRefused('Database port must be an integer.') from None
    if not 1 <= port <= 65535:
        raise ProvisioningRefused('Database port is out of range.')
    local = host.lower() in {'localhost', '127.0.0.1', '::1'}
    if (choice == 'local') != local:
        raise ProvisioningRefused('Host does not match the selected environment.')
    config = dict(host=host, port=port, database=name,
                  user=values[prefix + 'USER'], password=values[prefix + 'PASSWORD'],
                  autocommit=False, connection_timeout=10)
    if choice == 'tidb':
        ca = values.get(prefix + 'SSL_CA')
        if not ca or not Path(ca).is_file():
            raise ProvisioningRefused('Hosted TiDB requires an existing TIDB_DB_SSL_CA file.')
        config.update(ssl_ca=ca, ssl_verify_cert=True, ssl_verify_identity=True,
                      ssl_disabled=False)
    return config


def target_name(config):
    return f"{config['host']}:{config['port']}/{config['database']}"


def create_administrator(config, confirmation, username, display_name, password):
    if confirmation != target_name(config):
        raise ProvisioningRefused('Database target confirmation did not match.')
    from routers.auth import UserCreate, insert_account
    try:
        account = UserCreate(username=username, display_name=display_name,
                             password=password, role='admin')
    except ValidationError:
        raise ProvisioningRefused('Invalid account details; password length must be 12–512 characters.') from None
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(**config)
        cursor = conn.cursor()
        cursor.execute('SELECT DATABASE()')
        if cursor.fetchone()[0] != config['database']:
            raise ProvisioningRefused('Connected database does not match the confirmed target.')
        if config.get('ssl_verify_identity'):
            cursor.execute("SHOW SESSION STATUS LIKE 'Ssl_cipher'")
            cipher = cursor.fetchone()
            if not cipher or not cipher[1]:
                raise ProvisioningRefused('Hosted connection did not negotiate TLS.')
        # The existing unique username constraint also protects concurrent runs.
        insert_account(cursor, account)
        conn.commit()
    except mysql.connector.IntegrityError as exc:
        if conn is not None:
            conn.rollback()
        if exc.errno == 1062:
            raise ProvisioningRefused('Username already exists.') from None
        raise ProvisioningRefused('Account creation failed a database constraint.') from None
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        if conn is not None:
            conn.close()


def main():
    if not sys.stdin.isatty():
        raise ProvisioningRefused('Use an interactive terminal with hidden password input.')
    choice = input('Environment (local/tidb): ').strip().lower()
    values = {**dotenv_values(Path(__file__).with_name('.env')), **os.environ}
    config = configuration(choice, values)
    target = target_name(config)
    print(f'Database target: {target}')
    confirmation = input('Retype the complete target to confirm: ')
    if confirmation != target:
        raise ProvisioningRefused('Database target confirmation did not match.')
    username = input('Administrator username: ')
    display_name = input('Display name: ')
    with warnings.catch_warnings():
        warnings.simplefilter('error', GetPassWarning)
        password = getpass('New password: ')
        if password != getpass('Confirm password: '):
            raise ProvisioningRefused('Passwords did not match.')
    # Configure only this process before importing shared authentication helpers.
    # Database connections below always use the explicit, selected config.
    for key, value in {'HOST': config['host'], 'PORT': str(config['port']),
                       'NAME': config['database'], 'USER': config['user'],
                       'PASSWORD': config['password']}.items():
        os.environ['DB_' + key] = value
    create_administrator(config, confirmation, username, display_name, password)
    print('Administrator account created.')


if __name__ == '__main__':
    try:
        main()
    except ProvisioningRefused as exc:
        sys.exit(str(exc))
    except (EOFError, KeyboardInterrupt, GetPassWarning):
        sys.exit('Cancelled or hidden password input unavailable.')
    except Exception:
        sys.exit('Provisioning failed. Verify configuration and account state before retrying; no fallback was attempted.')
