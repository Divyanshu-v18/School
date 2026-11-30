from typing import List, Optional
from models.safe import SafeFormModel


class SubjectClassAssignment(SafeFormModel):
    class_id: int
    teacher_id: Optional[int] = None
    periods_per_week: Optional[int] = None
    notes: Optional[str] = None


class SubjectCreate(SafeFormModel):
    name: str
    description: Optional[str] = None
    assignments: Optional[List[SubjectClassAssignment]] = None


class SubjectUpdate(SafeFormModel):
    name: str
    description: Optional[str] = None
    assignments: Optional[List[SubjectClassAssignment]] = None


class ClassSubjectBatchAssign(SafeFormModel):
    subject_id: int
    class_ids: List[int]
    teacher_id: Optional[int] = None
    periods_per_week: Optional[int] = None
    notes: Optional[str] = None


class ClassSubjectUpdate(SafeFormModel):
    teacher_id: Optional[int] = None
    periods_per_week: Optional[int] = None
    notes: Optional[str] = None


class ClassSubjectCopy(SafeFormModel):
    source_class_id: int
    target_class_ids: List[int]
