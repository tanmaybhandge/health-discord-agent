from datetime import datetime

from pydantic import BaseModel


class LabReportCreate(BaseModel):
    collected_at: datetime
    bilirubin_total: float | None = None
    bilirubin_direct: float | None = None
    bilirubin_indirect: float | None = None
    alt: float | None = None
    ast: float | None = None
    alp: float | None = None
    total_proteins: float | None = None
    albumin: float | None = None
    globulin: float | None = None
    alb_glob_ratio: float | None = None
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
    steps: int | None = None
    notes: str | None = None


class VitalReadingRead(VitalReadingCreate):
    id: int

    class Config:
        from_attributes = True


class MedicationScheduleUpdate(BaseModel):
    medicine_name: str | None = None
    dosage: str | None = None
    instruction: str | None = None
    slot: str | None = None
    reminder_time: str | None = None
    reason: str | None = None


class LabReportParseResult(BaseModel):
    collected_at: datetime
    bilirubin_total: float | None = None
    bilirubin_direct: float | None = None
    bilirubin_indirect: float | None = None
    alt: float | None = None
    ast: float | None = None
    alp: float | None = None
    total_proteins: float | None = None
    albumin: float | None = None
    globulin: float | None = None
    alb_glob_ratio: float | None = None
    notes: str | None = None


class SamsungHealthVitalIngest(BaseModel):
    external_id: str | None = None
    recorded_at: datetime
    pulse: int | None = None
    systolic_bp: int | None = None
    diastolic_bp: int | None = None
    weight_kg: float | None = None
    spo2: int | None = None
    steps: int | None = None
    source: str = "samsung_health"
    device: str | None = None
    notes: str | None = None


class SamsungHealthBatchIngest(BaseModel):
    records: list[SamsungHealthVitalIngest]
