"""Transaction wiring checks; these do not prove database isolation."""
from contextlib import contextmanager
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "admin/backend"))
from routers import dashboard, fees


def test_dashboard_shares_cursor_with_fee_overview(monkeypatch):
    statements = []
    scopes = []

    class Cursor:
        def execute(self, sql, params=()):
            statements.append(sql)

        def fetchone(self):
            return dict(total_students=5, total_classes=2, total_teachers=3,
                        active_notices=0, upcoming_exams=0, total_fees_collected=100)

        def fetchall(self):
            return []

    cursor = Cursor()

    @contextmanager
    def context(**kwargs):
        scopes.append(kwargs)
        yield cursor, None

    def overview(cur, year):
        assert cur is cursor
        return {"summary": {"collected": 100}}

    monkeypatch.setattr(dashboard, "db_cursor", context)
    monkeypatch.setattr(fees, "fee_overview_from_cursor", overview)
    result = dashboard.get_dashboard_stats()
    assert len(scopes) == 1
    assert statements[:3] == [
        "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ",
        "SET TRANSACTION READ ONLY",
        "START TRANSACTION WITH CONSISTENT SNAPSHOT",
    ]
    assert all(sql.lstrip().startswith("SELECT") for sql in statements[3:])
    assert not any("FOR UPDATE" in sql or "FOR SHARE" in sql for sql in statements)
    assert result["total_students"] == 5
    assert result["total_teachers"] == 3
    assert result["total_fees_collected"] == 100
    assert result["fee_summary"] == {"collected": 100}
    assert set(result) == {"fee_academic_year", "fee_summary", "total_students",
        "total_teachers", "total_classes", "attendance_today", "active_notices",
        "upcoming_exams", "total_fees_collected", "recent_notices", "upcoming_events"}
