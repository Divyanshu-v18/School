"""Validation models shared by the fee-management API."""

from typing import Optional
from decimal import Decimal

from pydantic import Field, field_validator

from models.safe import SafeFormModel


class FeeOverviewQuery(SafeFormModel):
    """Academic-year filter used by the fee overview dashboard."""

    academic_year: str = Field(pattern=r"^\d{4}-\d{4}$")

    @field_validator("academic_year")
    @classmethod
    def validate_year_range(cls, value: str) -> str:
        start, end = (int(part) for part in value.split("-"))
        if end != start + 1:
            raise ValueError("Academic year must contain consecutive years.")
        return value


class FeeHeadIn(SafeFormModel):
    name: str = Field(min_length=1, max_length=80)
    frequency: str = Field(pattern=r"^(monthly|quarterly|half_yearly|yearly|one_time)$")
    due_day: Optional[int] = Field(default=None, ge=1, le=28)
    description: Optional[str] = Field(default=None, max_length=255)
    late_fee: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2, max_digits=10)


class FeeHeadEdit(FeeHeadIn):
    frequency: Optional[str] = Field(default=None, pattern=r"^(monthly|quarterly|half_yearly|yearly|one_time)$")


class FeeStructureItem(SafeFormModel):
    class_name: str = Field(min_length=1, max_length=40)
    head_id: int = Field(gt=0)
    amount: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2, max_digits=10)


class FeeStructureBulk(SafeFormModel):
    academic_year: str = Field(pattern=r"^\d{4}-\d{4}$")
    items: list[FeeStructureItem] = Field(min_length=1, max_length=300)


class FeePaymentUpdate(SafeFormModel):
    """Admin update of one fee installment (a month, or a whole non-monthly fee)."""

    academic_year: str = Field(pattern=r"^\d{4}-\d{4}$")
    student_id: int = Field(gt=0)
    student_name: Optional[str] = Field(default=None, max_length=60)
    fee_type: str = Field(min_length=1, max_length=50)
    period: str = Field(pattern=r"^(\d{4}-(0[1-9]|1[0-2])|ALL)$")
    status: str = Field(pattern=r"^(Paid|Partial|Pending)$")
    amount_paid: Optional[Decimal] = Field(default=None, gt=0, decimal_places=2, max_digits=10)
    payment_date: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    payment_mode: Optional[str] = Field(default=None, pattern=r"^(Cash|Online|Cheque|UPI)$")
    remarks: Optional[str] = Field(default=None, max_length=255)
    waive_fine: Optional[bool] = None
    idempotency_key: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")

class FeePaymentReversalIn(SafeFormModel):
    """Admin request to reverse a specific payment transaction."""
    reason: str = Field(min_length=3, max_length=255)

class FineWaiverUpdate(SafeFormModel):
    """Admin update for waiving a student's late fee."""

    academic_year: str = Field(pattern=r"^\d{4}-\d{4}$")
    student_id: int = Field(gt=0)
    fee_type: str = Field(min_length=1, max_length=80)
    period: str = Field(pattern=r"^(\d{4}-(0[1-9]|1[0-2])|ALL)$")
    waived: bool
    reason: Optional[str] = Field(default=None, max_length=255)

class AdvanceAdjustment(SafeFormModel):
    preview_revision: Optional[str] = None
    student_id: int = Field(gt=0)
    academic_year: str = Field(pattern=r"^\d{4}-\d{4}$")
    source_head: int = Field(gt=0)
    destination_head: int = Field(gt=0)
    amount: Decimal = Field(gt=0, decimal_places=2, max_digits=12)
    reason: str = Field(min_length=3,max_length=255)
    request_key: str = Field(min_length=1,max_length=60)
