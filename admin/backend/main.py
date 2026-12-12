
"""
Main FastAPI Application Entrypoint.
Initializes FastAPI, mounts CORS middleware, and includes all modular feature routers.
"""

import base64
import logging
import os
import secrets

logger = logging.getLogger(__name__)

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from pathlib import Path

from dotenv import load_dotenv
from starlette.concurrency import run_in_threadpool

from fastapi import FastAPI, Depends, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from database import get_db_connection
from security import get_allowed_origins

from routers.dashboard import router as dashboard_router
from routers.teachers import router as teachers_router
from routers.students import router as students_router
from routers.subjects import router as subjects_router
from routers.attendance import router as attendance_router
from routers.fees import router as fees_router
from routers.exams import router as exams_router
from routers.timetable import router as timetable_router
from routers.calendar import router as calendar_router
from routers.settings import router as settings_router
from routers.transport import router as transport_router
from routers.salary import router as salary_router
from routers.non_teaching_staff import router as non_teaching_staff_router
from routers.class_settings import router as class_settings_router
from routers.assignments import router as assignments_router

from routers.auth import router as auth_router
from routers.auth import (
    SESSION_COOKIE_NAME,
    get_authenticated_user,
    require_admin_session,
)

from rbac import require_permission


# Load environment variables.
_ENV_FILE = Path(__file__).resolve().parent / ".env"

if _ENV_FILE.is_file():
    load_dotenv(dotenv_path=_ENV_FILE)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Prepare and reconcile the fee ledger before serving requests."""
    from services.fee_defaults import startup_defaults
    from database import db_cursor
    def prepare_fees():
        try:
            with db_cursor() as (cursor, _):
                startup_defaults(cursor)
        except Exception as exc:
            raise RuntimeError("Fee schema or head mapping is not ready. See Database/README.md.") from exc
    await run_in_threadpool(prepare_fees)
    from routers.fees import reconcile
    await run_in_threadpool(reconcile)
    yield


app = FastAPI(
    title="School Management System API",
    description="Backend API for School Administration, Students, Teachers, and Academics",
    version="1.0.0",
    lifespan=lifespan,
)


# Cookie sessions require credentialed CORS.
# Origins remain explicitly validated by get_allowed_origins().
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Academic-Session-Revision"],
)


DOCS_PATHS = {
    "/docs",
    "/docs/oauth2-redirect",
    "/redoc",
    "/openapi.json",
    "/api/docs",
    "/api/docs/oauth2-redirect",
    "/api/redoc",
}


def _verify_docs_credentials(auth_header: str | None) -> bool:
    """Verify HTTP Basic credentials for documentation endpoints."""

    docs_user = os.getenv("DOCS_USERNAME", "").strip()
    docs_pass = os.getenv("DOCS_PASSWORD", "")

    if not docs_user or not docs_pass:
        return False

    if not auth_header:
        return False

    scheme, _, param = auth_header.partition(" ")

    if scheme.lower() != "basic" or not param.strip():
        return False

    try:
        decoded = base64.b64decode(param.strip()).decode("utf-8")
        username, sep, password = decoded.partition(":")

        if not sep:
            return False

        return (
            secrets.compare_digest(username, docs_user)
            and secrets.compare_digest(password, docs_pass)
        )

    except Exception:
        return False


@app.middleware("http")
async def enforce_api_rbac(request: Request, call_next):
    """Authenticate, authorize, and apply origin-based CSRF protection."""

    path = request.url.path
    normalized_path = path.rstrip("/") if path != "/" else "/"

    # Cookie authentication is ambient browser credential material.
    # Require a configured frontend Origin for unsafe requests.
    origin = request.headers.get("origin")
    trusted_origins = set(get_allowed_origins())

    is_unsafe_method = request.method not in {
        "GET", "HEAD", "OPTIONS"
    }

    has_session_cookie = bool(
        request.cookies.get(SESSION_COOKIE_NAME)
    )

    if is_unsafe_method and path == "/api/auth/login":

        if origin not in trusted_origins:
            return JSONResponse(
                {"detail": "Untrusted request origin."},
                status_code=403,
            )

    elif is_unsafe_method and has_session_cookie:

        if origin not in trusted_origins:
            return JSONResponse(
                {
                    "detail": (
                        "A trusted Origin is required for "
                        "cookie-authenticated changes."
                    )
                },
                status_code=403,
            )

    # Protect API documentation with HTTP Basic authentication.
    if normalized_path in DOCS_PATHS:

        if not _verify_docs_credentials(
            request.headers.get("Authorization")
        ):
            return JSONResponse(
                {
                    "detail": (
                        "Invalid or missing documentation credentials."
                    )
                },
                status_code=401,
                headers={"WWW-Authenticate": "Basic"},
            )

        return await call_next(request)

    # Public endpoints.
    if (
        path in {
            "/",
            "/api/auth/login",
            "/api/auth/logout",
            "/api/auth/verify",
        }
        or request.method == "OPTIONS"
    ):
        return await call_next(request)

    try:
        # Authenticate the user.
        user = await run_in_threadpool(
            get_authenticated_user,
            request.headers.get("Authorization"),
            request.cookies.get(SESSION_COOKIE_NAME),
        )

        # Enforce role-based permissions.
        # Admin, teacher and staff permissions remain controlled by rbac.py.
        require_permission(
            user["role"],
            request.method,
            path,
        )

        request.state.user = user

    except HTTPException as exc:

        return JSONResponse(
            {"detail": exc.detail},
            status_code=exc.status_code,
            headers=exc.headers or {},
        )

    return await call_next(request)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Add baseline security headers to every API response."""

    response = await call_next(request)

    response.headers.setdefault(
        "X-Content-Type-Options", "nosniff"
    )

    response.headers.setdefault(
        "X-Frame-Options", "DENY"
    )

    response.headers.setdefault(
        "Referrer-Policy", "no-referrer"
    )

    response.headers.setdefault(
        "Cache-Control", "no-store"
    )

    return response


@app.get("/")
def home():
    """Health check endpoint confirming backend availability."""

    return {
        "message": "School Management Backend is running"
    }


@app.get("/test-db", dependencies=[Depends(require_admin_session)])
def test_database():
    """Diagnostic endpoint checking MySQL database connectivity."""

    connection = None

    try:
        connection = get_db_connection()

        if connection.is_connected():
            return {
                "message": "MySQL connection successful"
            }

        logger.error("Database connectivity test failed: connection reports disconnected")
        raise HTTPException(status_code=503, detail="MySQL connection failed")

    except HTTPException:
        raise
    except Exception:
        logger.exception("Database connectivity test failed")
        raise HTTPException(status_code=503, detail="MySQL connection failed")

    finally:

        if connection is not None:
            try:
                connection.close()
            except Exception:
                logger.exception("Database connectivity test cleanup failed")


# Mount all modular feature routers.

# Public authentication endpoints.
app.include_router(auth_router)


# Protected management endpoints.
# Access is enforced by the RBAC middleware above.
admin_routers = [
    dashboard_router,
    teachers_router,
    students_router,
    subjects_router,
    attendance_router,
    fees_router,
    exams_router,
    timetable_router,
    calendar_router,
    class_settings_router,
    settings_router,
    transport_router,
    salary_router,
    non_teaching_staff_router,
    assignments_router,
]


for router in admin_routers:
    app.include_router(router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )
