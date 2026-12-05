"""Pydantic validation models for Assignment creation and responses."""

from datetime import date
from typing import Literal, Optional

from pydantic import Field, field_validator

from models.safe import SafeFormModel


class AssignmentCreate(SafeFormModel):
    """Payload to create a persistent class assignment."""

    title: str = Field(min_length=1, max_length=200)
    class_id: int = Field(gt=0)
    section: Optional[str] = Field(default=None, max_length=10)
    class_subject_id: int = Field(gt=0)
    due_date: date
    instructions: Optional[str] = Field(default=None, max_length=2000)
    request_key: str = Field(
        min_length=8,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    @field_validator("section", mode="before")
    @classmethod
    def normalize_section(cls, value):
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip().upper()
            return cleaned or None
        return value

    @field_validator("instructions", mode="before")
    @classmethod
    def normalize_instructions(cls, value):
        if value is None:
            return None
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value


class AssignmentTransitionRequest(SafeFormModel):
    """Optional idempotency payload for publish/unpublish transitions."""

    request_key: Optional[str] = Field(
        default=None,
        min_length=8,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    expected_status: Optional[Literal["Draft", "Published"]] = None
