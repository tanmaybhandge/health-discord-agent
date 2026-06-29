from datetime import datetime

from pydantic import BaseModel


class LabReportCreate(BaseModel):
    collected_at: datetime
    bilirubin_total: float | None = None
    alt: float | None = None
    ast: float | None = None
    alp: float | None = None
    notes: str | None = None


class LabReportRead(LabReportCreate):
    id: int

    class Config:
        from_attributes = True


class VitalReadingCreate(BaseModel):
    recorded_at: datetime
    pulse: int | None = None
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    weight_kg: float | None = None
    spo2: int | None = None
    notes: str | None = None


class VitalReadingRead(VitalReadingCreate):
    id: int

    class Config:
        from_attributes = True
