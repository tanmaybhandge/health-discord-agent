import enum
from datetime import date, datetime, time

from sqlalchemy import Date, DateTime, Enum, Float, ForeignKey, Integer, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class MedicineTime(enum.Enum):
    PRE_BREAKFAST = "PRE_BREAKFAST"
    POST_BREAKFAST = "POST_BREAKFAST"
    POST_LUNCH = "POST_LUNCH"
    POST_DINNER = "POST_DINNER"


class LogStatus(enum.Enum):
    PENDING = "PENDING"
    TAKEN = "TAKEN"
    SKIPPED = "SKIPPED"
    MISSED = "MISSED"


class EventType(enum.Enum):
    LFT = "LFT"
    DOCTOR_APPOINTMENT = "DOCTOR_APPOINTMENT"


class MedicationSchedule(Base):
    __tablename__ = "medication_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    medicine_name: Mapped[str] = mapped_column(String(120), nullable=False)
    dosage: Mapped[str] = mapped_column(String(80), nullable=False)
    instruction: Mapped[str] = mapped_column(String(255), nullable=False)
    slot: Mapped[MedicineTime] = mapped_column(Enum(MedicineTime), nullable=False)
    reminder_time: Mapped[time] = mapped_column(Time, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True)


class MedicationLog(Base):
    __tablename__ = "medication_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    schedule_id: Mapped[int] = mapped_column(ForeignKey("medication_schedules.id"), nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    status: Mapped[LogStatus] = mapped_column(Enum(LogStatus), default=LogStatus.PENDING)
    response_note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    escalation_count: Mapped[int] = mapped_column(Integer, default=0)
    escalated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    schedule: Mapped[MedicationSchedule] = relationship()


class EventReminder(Base):
    __tablename__ = "event_reminders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[EventType] = mapped_column(Enum(EventType), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)


class LabReport(Base):
    __tablename__ = "lab_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    bilirubin_total: Mapped[float | None] = mapped_column(Float, nullable=True)
    bilirubin_direct: Mapped[float | None] = mapped_column(Float, nullable=True)
    bilirubin_indirect: Mapped[float | None] = mapped_column(Float, nullable=True)
    alt: Mapped[float | None] = mapped_column(Float, nullable=True)
    ast: Mapped[float | None] = mapped_column(Float, nullable=True)
    alp: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_proteins: Mapped[float | None] = mapped_column(Float, nullable=True)
    albumin: Mapped[float | None] = mapped_column(Float, nullable=True)
    globulin: Mapped[float | None] = mapped_column(Float, nullable=True)
    alb_glob_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class VitalReading(Base):
    __tablename__ = "vital_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pulse: Mapped[int | None] = mapped_column(Integer, nullable=True)
    systolic_bp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    diastolic_bp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    spo2: Mapped[int | None] = mapped_column(Integer, nullable=True)
    steps: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(60), default="manual")
    device: Mapped[str | None] = mapped_column(String(120), nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(120), nullable=True, unique=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MedicationDoseChange(Base):
    __tablename__ = "medication_dose_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    old_schedule_id: Mapped[int] = mapped_column(ForeignKey("medication_schedules.id"), nullable=False)
    new_schedule_id: Mapped[int] = mapped_column(ForeignKey("medication_schedules.id"), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    old_schedule: Mapped[MedicationSchedule] = relationship(foreign_keys=[old_schedule_id])
    new_schedule: Mapped[MedicationSchedule] = relationship(foreign_keys=[new_schedule_id])
