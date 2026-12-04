import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "admin/backend"))

from routers.auth import _lockout_seconds, _lockout_error


def test_progressive_lockout_thresholds():
    assert [_lockout_seconds(i) for i in range(1, 12)] == [
        0, 0, 300, 0, 1800, 0, 10800, 0, 43200, 86400, 86400
    ]


def test_active_lockout_returns_server_countdown_and_expiry_is_allowed():
    now = datetime(2026, 1, 1, 12, 0, 0)
    error = _lockout_error(
        {"locked_until": now + timedelta(seconds=301)}, now
    )
    assert error is not None
    assert error.status_code == 429
    assert error.headers["Retry-After"] == "301"
    assert error.detail["retry_after_seconds"] == 301
    assert _lockout_error({"locked_until": now}, now) is None
