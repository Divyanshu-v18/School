from models.safe import SafeFormModel
from typing import Literal, Optional
from pydantic import Field, model_validator


class Timetable(SafeFormModel):
    class_name: str
    section: str
    day_of_week: Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    period_number: int = Field(gt=0)
    subject: str
    teacher_name: Optional[str] = None
    start_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")

    @model_validator(mode="after")
    def validate_time_range(self):
        if self.start_time >= self.end_time:
            raise ValueError("End time must follow start time.")
        return self
