from pydantic import Field
from models.safe import SafeFormModel
from typing import Optional
from datetime import date

class TransportVehicle(SafeFormModel):
    vehicle_number: str
    vehicle_type: str = "Bus"
    model_name: str
    capacity: int = Field(gt=0)
    route_name: str
    fitness_expiry: Optional[date] = None
    status: str = "Active"

class TransportDriver(SafeFormModel):
    full_name: str
    phone: str
    license_number: str
    vehicle_id: Optional[int] = None
    status: str = "Active"

class TransportAssignment(SafeFormModel):
    route_name: str = Field(min_length=1, max_length=100, pattern=r"\S")
    pickup_drop_stop: str = Field(min_length=1, max_length=150, pattern=r"\S")
    vehicle_id: Optional[int] = Field(default=None, gt=0)
    emergency_contact: Optional[str] = Field(default=None, max_length=20)


class TransportStudent(TransportAssignment):
    student_id: int = Field(gt=0)
