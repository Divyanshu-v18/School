from datetime import date
from typing import List, Optional

from models.safe import SafeFormModel


class ExamCreate(SafeFormModel):
    name: str
    academic_year: Optional[str] = None
    term: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    default_max_marks: int = 100
    class_ids: List[int]


class ExamUpdate(SafeFormModel):
    name: str
    academic_year: Optional[str] = None
    term: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    default_max_marks: int = 100
    class_ids: Optional[List[int]] = None


class ExamClassSubjectUpdate(SafeFormModel):
    max_marks: Optional[int] = None
    is_active: Optional[bool] = None


class ExamAddClasses(SafeFormModel):
    class_ids: List[int]


class ExamDuplicate(SafeFormModel):
    name: str


class ResultEntryItem(SafeFormModel):
    student_id: int
    marks_obtained: int


class ResultBatchUpsert(SafeFormModel):
    class_subject_id: int
    entries: List[ResultEntryItem]
