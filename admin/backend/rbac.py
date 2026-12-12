
"""Server-side role and endpoint permission policy."""

import json

from fastapi import HTTPException

ROLES = {"admin", "teacher", "staff"}

# Each entry is an exact path or a path template.
# For example, /students/{student_id} matches one student ID,
# but does not match /students/details.
ROLE_PERMISSIONS = {
    "teacher": {
        ("GET", "/students"),
        ("GET", "/subjects"),
        ("GET", "/classes"),
        ("GET", "/settings/classes"),
        ("GET", "/classes/{class_id}/subjects"),
        ("GET", "/teachers"),
        ("GET", "/attendance"),
        ("POST", "/attendance"),
        ("GET", "/staff-attendance/roster"),
        ("GET", "/staff-attendance"),
        ("POST", "/staff-attendance"),
        ("GET", "/teacher-attendance"),
        ("POST", "/teacher-attendance"),
        ("GET", "/exams"),
        ("GET", "/exams/{exam_id}"),
        ("GET", "/exams/{exam_id}/class-subjects"),
        ("GET", "/exams/{exam_id}/results"),
        ("GET", "/exams/{exam_id}/result-sheet"),
        ("GET", "/exams/{exam_id}/students/{student_id}/report"),
        ("POST", "/exams/{exam_id}/results/batch"),
        ("GET", "/students/{student_id}/marks"),
        ("GET", "/timetable"),
        ("GET", "/teachers/{teacher_id}/academic"),
        ("GET", "/calendar/events"),
        ("GET", "/assignments"),
        ("POST", "/assignments"),
        ("POST", "/assignments/{assignment_id}/publish"),
        ("POST", "/assignments/{assignment_id}/unpublish"),
    },
    "staff": {
    # Existing student, teacher and other permissions...
    ("GET", "/calendar/events"),
    ("GET", "/settings/classes"),

    # Fees - Read access
    ("GET", "/settings/academic-session"),
    ("GET", "/fees/advances"),
    ("GET", "/fees/overview"),
    ("GET", "/fees/heads"),
    ("GET", "/fees/structures"),
    ("GET", "/fees/payment-records"),
    ("GET", "/fees/class-students"),
    ("GET", "/fees/all-students"),
    ("GET", "/fees/student-payments"),

    # Fees - Payment collection
    ("PUT", "/fees/student-payments"),

    # Existing transport permissions...
    },
}


def _path_matches(template: str, path: str) -> bool:
    """Match an exact route template, including single path parameters."""
    template_parts = template.strip("/").split("/")
    path_parts = path.strip("/").split("/")

    if len(template_parts) != len(path_parts):
        return False

    return all(
        (
            expected.startswith("{")
            and expected.endswith("}")
            and bool(actual)
        )
        or expected == actual
        for expected, actual in zip(template_parts, path_parts)
    )


def is_allowed(role: str, method: str, path: str) -> bool:
    """Return whether a role may use a specific method and endpoint."""
    if role not in ROLES:
        return False

    # Admin access is intentionally unrestricted for non-public API routes.
    if role == "admin":
        return True

    # Protect personally identifiable student and teacher detail views.
    if path in {"/students/details", "/teachers/details"}:
        return False

    return any(
        allowed_method == method
        and _path_matches(allowed_path, path)
        for allowed_method, allowed_path in ROLE_PERMISSIONS.get(role, set())
    )


def require_permission(role: str, method: str, path: str) -> None:
    """Raise 403 when a role lacks permission."""
    if not is_allowed(role, method, path):
        raise HTTPException(
            status_code=403,
            detail="Your role is not permitted to perform this action.",
        )

class TeacherScope:
    """Verified teacher identity and (class-subject, class, section) permissions."""

    def __init__(self, teacher_id, teacher_name, groups):
        self.teacher_id = teacher_id
        self.teacher_name = teacher_name
        self.groups = groups

    def enrollment_filter(self, class_column, section_column, subject_id=None):
        # Column expressions are supplied only by backend queries.
        pairs = sorted({(name, section) for subject, name, section in self.groups
                        if subject_id is None or subject == subject_id})
        if not pairs:
            raise HTTPException(403, "No verified teaching assignment for this scope.")
        clause = " OR ".join(f"({class_column} = %s AND {section_column} = %s)" for _ in pairs)
        return "(" + clause + ")", tuple(value for pair in pairs for value in pair)

    def require_student(self, cur, student_id):
        clause, params = self.enrollment_filter("TRIM(class)", "section")
        cur.execute("SELECT student_id FROM student_personal_details WHERE student_id=%s AND " + clause,
                    (student_id, *params))
        if not cur.fetchone():
            raise HTTPException(403, "Student outside assigned classes or sections.")


def teacher_scope(request, cur, *, writing=False):
    """Read administrator-maintained teacher_scope_<app user ID> on this transaction."""
    principal = getattr(request.state, "user", None) if request else None
    if not principal:
        raise HTTPException(401, "Authentication required.")
    if principal["role"] == "admin":
        return None
    if principal["role"] != "teacher" or type(principal.get("id")) is not int:
        raise HTTPException(403, "Teacher or administrator required.")
    lock = " FOR SHARE" if writing else ""
    cur.execute("SELECT setting_value FROM school_settings WHERE setting_key=%s" + lock,
                (f"teacher_scope_{principal['id']}",))
    row = cur.fetchone()
    try:
        binding = json.loads(row["setting_value"]) if row else {}
        teacher_id = binding["teacher_id"]
        if type(teacher_id) is not int or teacher_id <= 0:
            raise ValueError()
        grants = binding.get("assignments", [])
        if not isinstance(grants, list) or not all(
            isinstance(pair, list) and len(pair) == 2 and
            all(type(i) is int and i > 0 for i in pair) for pair in grants
        ):
            raise ValueError()
    except (TypeError, ValueError, KeyError):
        raise HTTPException(403, "Verified teacher permissions required.") from None
    cur.execute("SELECT t.teacher_id,t.full_name FROM teacher_details t JOIN staff_employees e ON e.teacher_id=t.teacher_id WHERE e.category='teaching' AND t.teacher_id=%s" + lock, (teacher_id,))
    teacher = cur.fetchone()
    if not teacher:
        raise HTTPException(403, "Verified teacher identity required.")
    groups = set()
    if grants:
        cur.execute("""SELECT cs.id AS assignment_id, sec.id AS section_id, c.name, sec.section
                       FROM class_subjects cs JOIN classes c ON c.id=cs.class_id
                       JOIN class_sections sec ON sec.class_id=c.id
                       WHERE cs.teacher_id=%s""" + lock, (teacher_id,))
        allowed = {tuple(pair) for pair in grants}
        groups = {(r["assignment_id"], r["name"], r["section"]) for r in cur.fetchall()
                  if (r["assignment_id"], r["section_id"]) in allowed}
    return TeacherScope(teacher_id, teacher["full_name"], groups)
