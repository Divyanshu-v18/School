from models.safe import SafeFormModel
from typing import Optional
from datetime import date


class Exam(SafeFormModel):
    exam_name: str
    class_name: Optional[str] = None
    subject: Optional[str] = None
    class_subject_id: Optional[int] = None
    exam_date: date
    max_marks: int = 100


class ExamResult(SafeFormModel):
    exam_id: int
    student_id: int
    student_name: str
    marks_obtained: int
    grade: Optional[str] = None
