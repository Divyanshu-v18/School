from datetime import date
from typing import Literal, Optional

from pydantic import field_validator, model_validator

from models.safe import SafeFormModel

EventCategory = Literal["general", "academic", "event", "holiday", "meeting", "urgent"]
EventAudience = Literal["all", "students", "teachers", "staff", "parents"]


class CalendarEvent(SafeFormModel):
    title: str
    description: Optional[str] = None
    start_date: date
    end_date: Optional[date] = None
    category: EventCategory = "event"
    is_urgent: bool = False
    is_pinned: bool = False
    show_on_calendar: bool = True
    audience: EventAudience = "all"

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        if not value:
            raise ValueError("Title is required.")
        if len(value) > 200:
            raise ValueError("Title must not exceed 200 characters.")
        return value

    @field_validator("category", mode="before")
    @classmethod
    def normalize_category(cls, value):
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("audience", mode="before")
    @classmethod
    def normalize_audience(cls, value):
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @model_validator(mode="after")
    def validate_dates_and_urgency(self):
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("End date must be on or after start date.")
        if self.category == "urgent":
            self.is_urgent = True
        return self
