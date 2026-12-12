"""Authentication, database-backed sessions, and account management."""
import base64
import hashlib
from ipaddress import ip_address
import logging
import os
from pathlib import Path
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

from dotenv import load_dotenv
from fastapi import APIRouter, Header, HTTPException, Request, Response
import mysql.connector
from pydantic import BaseModel, Field

from database import db_cursor
from rbac import ROLES
from models.safe import SafeFormModel

logger = logging.getLogger(__name__)

_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
if _ENV_FILE.is_file():
    load_dotenv(dotenv_path=_ENV_FILE)
else:
    load_dotenv()

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
SESSION_EXPIRATION_SECONDS = 8 * 60 * 60
SESSION_COOKIE_NAME = "abc_school_session"

_SESSION_CACHE: dict[str, tuple[float, dict]] = {}
_SESSION_CACHE_TTL = 60  # seconds
_SESSION_CACHE_MAX = 1000

def _cache_get(key: str):
    entry = _SESSION_CACHE.get(key)
    if entry and entry[0] > time.monotonic():
        return dict(entry[1])
    _SESSION_CACHE.pop(key, None)
    return None

def _cache_put(key: str, user: dict) -> None:
    if len(_SESSION_CACHE) >= _SESSION_CACHE_MAX:
        _SESSION_CACHE.clear()
    _SESSION_CACHE[key] = (time.monotonic() + _SESSION_CACHE_TTL, dict(user))


def _get_boolean_env(name: str, default: bool) -> bool:
    """Read a strictly validated boolean environment setting."""
    raw_value = os.getenv(name, str(default)).strip().lower()
    if raw_value in {"1", "true", "yes", "on"}:
        return True
    if raw_value in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError(f"{name} must be a boolean value.")


# HTTPS deployments must retain the secure-cookie default. Local HTTP
# development must opt in explicitly with SESSION_COOKIE_SECURE=false.
SESSION_COOKIE_SECURE = _get_boolean_env("SESSION_COOKIE_SECURE", True)
SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "lax").strip().lower()
if SESSION_COOKIE_SAMESITE not in {"lax", "strict", "none"}:
    raise RuntimeError("SESSION_COOKIE_SAMESITE must be lax, strict, or none.")
if SESSION_COOKIE_SAMESITE == "none" and not SESSION_COOKIE_SECURE:
    raise RuntimeError("SESSION_COOKIE_SAMESITE=none requires SESSION_COOKIE_SECURE=true.")

# Account lockout policy.  State is stored in app_login_attempts; these
# constants are only policy, never mutable authentication state.
LOCKOUT_SECONDS = {
    3: 5 * 60,
    5: 30 * 60,
    7: 3 * 60 * 60,
    9: 12 * 60 * 60,
    10: 24 * 60 * 60,
}


def _lockout_seconds(failed_attempts: int) -> int:
    """Return the lock duration triggered by this cumulative failure count."""
    if failed_attempts >= 11:
        return 24 * 60 * 60
    return LOCKOUT_SECONDS.get(failed_attempts, 0)


def _utc_now() -> datetime:
    """Return a naive UTC datetime suitable for MySQL DATETIME columns."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _ensure_login_state(cur, user_id: int, *, lock: bool = False) -> dict:
    """Create and read one durable state row for an existing account."""
    cur.execute(
        """INSERT INTO app_login_attempts (user_id)
           VALUES (%s)
           ON DUPLICATE KEY UPDATE user_id = user_id""",
        (user_id,),
    )
    cur.execute(
        """SELECT user_id, failed_attempts, locked_until, last_failed_at
           FROM app_login_attempts WHERE user_id=%s"""
        + (" FOR UPDATE" if lock else ""),
        (user_id,),
    )
    state = cur.fetchone()
    if not state:
        raise HTTPException(503, "Authentication service is temporarily unavailable.")
    return state


def _lockout_error(state: dict, now: datetime) -> HTTPException | None:
    locked_until = state.get("locked_until")
    if not locked_until or locked_until <= now:
        return None
    remaining = max(1, int((locked_until - now).total_seconds()))
    return HTTPException(
        status_code=429,
        detail={
            "message": "This account is temporarily locked. Try again later.",
            "retry_after_seconds": remaining,
            "retry_at": locked_until.isoformat() + "Z",
        },
        headers={"Retry-After": str(remaining)},
    )

class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=512)
    role: Optional[str] = None

class UserCreate(SafeFormModel):
    username: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=12, max_length=512)
    role: str
    display_name: str = Field(min_length=1, max_length=100)

def _token_hash(token: str) -> str: return hashlib.sha256(token.encode()).hexdigest()

def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return "scrypt$" + base64.b64encode(salt + hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)).decode()

def _verify_password(password: str, encoded: str) -> bool:
    try:
        kind, payload = encoded.split("$", 1); raw = base64.b64decode(payload)
        return kind == "scrypt" and len(raw) == 80 and secrets.compare_digest(hashlib.scrypt(password.encode(), salt=raw[:16], n=2**14, r=8, p=1), raw[16:])
    except (ValueError, TypeError): return False

def _get_token(authorization: Optional[str]) -> Optional[str]:
    scheme, _, value = (authorization or "").partition(" ")
    return value.strip() if scheme.lower() == "bearer" and value.strip() else None

def _db_user(username: str):
    try:
        with db_cursor(dictionary=True) as (cur, _):
            cur.execute("SELECT user_id, username, password_hash, role, display_name, is_active FROM app_users WHERE username=%s", (username,))
            return cur.fetchone()
    except Exception as exc:
        logger.exception("Database error while retrieving user account")
        raise HTTPException(503, "Authentication service is temporarily unavailable.") from exc

def get_authenticated_user(
    authorization: Optional[str] = None,
    session_cookie: Optional[str] = None,
) -> dict:
    """Resolve a user from a cookie session or a legacy bearer client token."""
    token = session_cookie.strip() if session_cookie and session_cookie.strip() else _get_token(authorization)
    if not token: raise HTTPException(401, "Authentication required.", {"WWW-Authenticate": "Bearer"})
    key = _token_hash(token)
    cached = _cache_get(key)
    if cached:
        return cached
    try:
        with db_cursor(dictionary=True) as (cur, _):
            cur.execute("SELECT u.user_id,u.username,u.role,u.display_name FROM app_sessions s JOIN app_users u ON u.user_id=s.user_id WHERE s.token_hash=%s AND s.expires_at>UTC_TIMESTAMP() AND u.is_active=TRUE", (_token_hash(token),))
            account = cur.fetchone()
        if account:
            user = {"id": account["user_id"], "username": account["username"], "role": account["role"],
                    "name": account["display_name"], "avatar": account["display_name"][:2].upper()}
            _cache_put(key, user)
            return user
    except Exception as exc:
        logger.exception("Database error while verifying session")
        raise HTTPException(503, "Authentication service is temporarily unavailable.") from exc
    raise HTTPException(401, "Invalid or expired session.", {"WWW-Authenticate": "Bearer"})

def require_admin_session(request: Request, authorization: Optional[str] = Header(None)):
    user = get_authenticated_user(
        authorization,
        request.cookies.get(SESSION_COOKIE_NAME),
    )
    if user["role"] != "admin": raise HTTPException(403, "Administrator access required.")
    return user

@router.post("/login")
def login(req: LoginRequest, request: Request, response: Response):
    username = req.username.strip().lower()
    account = _db_user(username)
    # ASGI client is resolved by the server's trusted-proxy configuration.
    try:
        peer = str(ip_address(request.client.host)) if request.client else None
    except ValueError:
        peer = None
    agent = request.headers.get("user-agent", "")[:1024].lower()
    def label(options):
        return next((name for marker, name in options if marker in agent), "Unknown")
    os_label = label([("android","Android"), ("iphone","iOS"), ("ipad","iOS"),
                      ("windows","Windows"), ("mac os","macOS"), ("linux","Linux")])
    browser = label([("edg/","Edge"), ("firefox/","Firefox"), ("chrome/","Chrome"),
                     ("safari/","Safari")])
    device = label([("ipad","Tablet"), ("tablet","Tablet"), ("mobile","Mobile"),
                    ("windows","Desktop"), ("macintosh","Desktop"), ("x11","Desktop")])

    def audit(cur, status, failures=0, duration=0, until=None):
        cur.execute("""INSERT INTO login_attempt_logs
            (user_id, attempted_username, attempted_at, ip_address, operating_system,
             browser, device, status, failed_attempts, lock_seconds, locked_until)
            VALUES (%s,%s,UTC_TIMESTAMP(6),%s,%s,%s,%s,%s,%s,%s,%s)""",
            (account["user_id"] if account else None, req.username, peer, os_label,
             browser, device, status, failures, duration, until))

    # Unknown usernames have the same externally visible response as a bad
    # password.  They have no account row to lock and never create state.

    # A short read avoids expensive password work while an account is locked.
    # The state is checked again under FOR UPDATE before any counter change.
    try:
        if not account:
            with db_cursor() as (cur, _):
                audit(cur, "UNKNOWN_USER")
            raise HTTPException(401, "Invalid username or password.")
        with db_cursor(dictionary=True, autocommit=False) as (cur, connection):
            state = _ensure_login_state(cur, account["user_id"])
            now = _utc_now()
            lock_error = _lockout_error(state, now)
            if lock_error:
                audit(cur, "BLOCKED", state["failed_attempts"], _lockout_seconds(state["failed_attempts"]), state["locked_until"])
            connection.commit()
            if lock_error:
                raise lock_error

        valid = bool(
            account["is_active"]
            and _verify_password(req.password, account["password_hash"])
        )

        with db_cursor(dictionary=True, autocommit=False) as (cur, connection):
            # Re-read the account and lock its durable state. This closes the
            # race between the initial read/hash verification and the update.
            cur.execute(
                """SELECT user_id, username, password_hash, role, display_name, is_active
                   FROM app_users WHERE user_id=%s FOR UPDATE""",
                (account["user_id"],),
            )
            current = cur.fetchone()
            state = _ensure_login_state(cur, account["user_id"], lock=True)
            now = _utc_now()
            lock_error = _lockout_error(state, now)
            if lock_error:
                audit(cur, "BLOCKED", state["failed_attempts"], _lockout_seconds(state["failed_attempts"]), state["locked_until"])
                connection.commit()
                raise lock_error

            # A password change between the two reads invalidates the earlier
            # verification result without extending the lock duration.
            if current and current["password_hash"] != account["password_hash"]:
                valid = bool(
                    current["is_active"]
                    and _verify_password(req.password, current["password_hash"])
                )
            account = current

            if not account or not account["is_active"]:
                audit(cur, "DISABLED_ACCOUNT", state["failed_attempts"])
                connection.commit()
                raise HTTPException(401, "Invalid username or password.")

            if valid and req.role and req.role.lower() != account["role"]:
                audit(cur, "FAILED", state["failed_attempts"])
                connection.commit()
                raise HTTPException(403, "This account does not have the selected role.")

            if not valid:
                failed = int(state["failed_attempts"]) + 1
                duration = _lockout_seconds(failed)
                locked_until = (
                    now + timedelta(seconds=duration) if duration else None
                )
                cur.execute(
                    """UPDATE app_login_attempts
                       SET failed_attempts=%s, locked_until=%s, last_failed_at=%s
                       WHERE user_id=%s""",
                    (failed, locked_until, now, account["user_id"]),
                )
                audit(cur, "FAILED", failed, duration, locked_until)
                connection.commit()
                if locked_until:
                    remaining = max(1, int((locked_until - now).total_seconds()))
                    raise HTTPException(
                        status_code=429,
                        detail={
                            "message": "This account is temporarily locked. Try again later.",
                            "retry_after_seconds": remaining,
                            "retry_at": locked_until.isoformat() + "Z",
                        },
                        headers={"Retry-After": str(remaining)},
                    )
                raise HTTPException(401, "Invalid username or password.")

            cur.execute(
                """UPDATE app_login_attempts
                   SET failed_attempts=0, locked_until=NULL, last_failed_at=NULL
                   WHERE user_id=%s""",
                (account["user_id"],),
            )
            token = "session_" + secrets.token_urlsafe(32)
            cur.execute(
                """DELETE FROM app_sessions WHERE expires_at <= UTC_TIMESTAMP()"""
            )
            cur.execute(
                """INSERT INTO app_sessions (user_id, token_hash, expires_at)
                   VALUES (%s,%s,%s)""",
                (
                    account["user_id"],
                    _token_hash(token),
                    _utc_now() + timedelta(seconds=SESSION_EXPIRATION_SECONDS),
                ),
            )
            audit(cur, "SUCCESS")
            connection.commit()

        user = {
            "id": account["user_id"],
            "username": account["username"],
            "role": account["role"],
            "name": account["display_name"],
            "avatar": account["display_name"][:2].upper(),
        }
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=token,
            max_age=SESSION_EXPIRATION_SECONDS,
            httponly=True,
            secure=SESSION_COOKIE_SECURE,
            samesite=SESSION_COOKIE_SAMESITE,
            path="/",
        )
        # The raw token is intentionally never exposed to browser JavaScript.
        return {"success": True, "user": user, "expires_in": SESSION_EXPIRATION_SECONDS}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Database error while processing login")
        raise HTTPException(503, "Authentication service is temporarily unavailable.") from exc

@router.post("/logout")
def logout(request: Request, response: Response, authorization: Optional[str] = Header(None)):
    token = request.cookies.get(SESSION_COOKIE_NAME) or _get_token(authorization)
    if token:
        _SESSION_CACHE.pop(_token_hash(token), None)
        try:
            with db_cursor() as (cur, _): cur.execute("DELETE FROM app_sessions WHERE token_hash=%s", (_token_hash(token),))
        except Exception as exc:
            logger.exception("Database error during logout")
            raise HTTPException(503, "Authentication service is temporarily unavailable.") from exc
            
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=SESSION_COOKIE_SECURE,
        samesite=SESSION_COOKIE_SAMESITE,
    )
    return {"success": True}

@router.get("/verify")
def verify_session(request: Request, authorization: Optional[str] = Header(None)):
    return {
        "valid": True,
        "user": get_authenticated_user(
            authorization,
            request.cookies.get(SESSION_COOKIE_NAME),
        ),
    }

def insert_account(cur, user: UserCreate) -> dict:
    username = user.username.strip().lower()
    cur.execute(
        "INSERT INTO app_users (username,password_hash,role,display_name) VALUES (%s,%s,%s,%s)",
        (username, _hash_password(user.password), user.role, user.display_name.strip()),
    )
    return {"user_id": cur.lastrowid, "username": username, "role": user.role}


@router.post("/users")
def create_user(user: UserCreate, request: Request, authorization: Optional[str] = Header(None)):
    require_admin_session(request, authorization)
    # Administrator provisioning is deliberately unavailable through the API.
    if user.role.strip().casefold() == "admin":
        raise HTTPException(403, "Administrator accounts cannot be created through the API.")
    if user.role not in {"teacher", "staff"}:
        raise HTTPException(422, "Invalid role.")
    try:
        with db_cursor() as (cur, _):
            return insert_account(cur, user)
    
    except mysql.connector.IntegrityError as exc:
        if exc.errno == 1062:  # MySQL duplicate-entry error
            logger.warning(
                "Duplicate user creation rejected: %s",
                user.username.strip().lower(),
            )
            raise HTTPException(
                status_code=409,
                detail="Username already exists.",
            ) from exc

        logger.exception("Database integrity error while creating user")
        raise HTTPException(
            status_code=500,
            detail="A database constraint prevented the user from being created.",
        ) from exc

    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unexpected error while creating user")
        raise HTTPException(status_code=503, detail="Authentication service is temporarily unavailable.") from exc
        
