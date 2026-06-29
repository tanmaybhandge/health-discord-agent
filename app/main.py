import asyncio
from datetime import datetime

from fastapi import Depends, FastAPI
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy.orm import Session
from starlette.responses import Response

from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.discord_bot import discord_client, send_event_notification, send_medicine_notification
from app.metrics import event_notifications_total, medication_notifications_total, medication_responses_total
from app.models import EventType, LabReport, LogStatus, MedicationLog, MedicationSchedule, VitalReading
from app.schemas import LabReportCreate, LabReportRead, VitalReadingCreate, VitalReadingRead
from app.scheduler import setup_scheduler
from app.seed import reset_to_prescription_medications, seed_default_medications

app = FastAPI(title="Health Discord Agent")


def _start_discord_bot():
    if settings.discord_bot_token:
        asyncio.create_task(discord_client.start(settings.discord_bot_token))


@app.on_event("startup")
async def on_startup():
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        seed_default_medications(db)
    finally:
        db.close()

    setup_scheduler()
    _start_discord_bot()


@app.get("/health")
def healthcheck():
    return {"status": "ok"}


@app.get("/")
def root():
    return {
        "service": "Health Discord Agent",
        "status": "ok",
        "endpoints": {
            "health": "/health",
            "docs": "/docs",
            "metrics": "/metrics",
            "lab_reports": "/lab-reports",
            "vitals": "/vitals",
            "reset_prescription": "/admin/medications/reset-to-prescription",
        },
    }


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/lab-reports", response_model=LabReportRead)
def create_lab_report(payload: LabReportCreate, db: Session = Depends(get_db)):
    report = LabReport(**payload.model_dump())
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@app.get("/lab-reports", response_model=list[LabReportRead])
def list_lab_reports(db: Session = Depends(get_db)):
    return db.query(LabReport).order_by(LabReport.collected_at.desc()).all()


@app.post("/vitals", response_model=VitalReadingRead)
def create_vital(payload: VitalReadingCreate, db: Session = Depends(get_db)):
    vital = VitalReading(**payload.model_dump())
    db.add(vital)
    db.commit()
    db.refresh(vital)
    return vital


@app.get("/vitals", response_model=list[VitalReadingRead])
def list_vitals(db: Session = Depends(get_db)):
    return db.query(VitalReading).order_by(VitalReading.recorded_at.desc()).limit(200).all()


@app.get("/medication-schedules")
def list_medication_schedules(db: Session = Depends(get_db)):
    meds = (
        db.query(MedicationSchedule)
        .filter(MedicationSchedule.is_active.is_(True))
        .order_by(MedicationSchedule.reminder_time.asc(), MedicationSchedule.id.asc())
        .all()
    )
    return [
        {
            "medicine_name": med.medicine_name,
            "dosage": med.dosage,
            "instruction": med.instruction,
            "slot": med.slot.value,
            "reminder_time": med.reminder_time.strftime("%H:%M"),
        }
        for med in meds
    ]


@app.post("/medication-log/{log_id}/status")
def update_medication_status(log_id: int, status: str, db: Session = Depends(get_db)):
    log = db.get(MedicationLog, log_id)
    if not log:
        return {"ok": False, "message": "Medication log not found"}

    try:
        enum_status = LogStatus(status.upper())
    except ValueError:
        return {"ok": False, "message": "Invalid status. Use TAKEN/SKIPPED/MISSED."}

    log.status = enum_status
    db.commit()
    medication_responses_total.labels(status=enum_status.value).inc()
    return {"ok": True, "status": enum_status.value}


@app.post("/test/notify/medicine")
async def test_medicine_notification(db: Session = Depends(get_db)):
    schedule = (
        db.query(MedicationSchedule)
        .filter(MedicationSchedule.is_active.is_(True))
        .order_by(MedicationSchedule.reminder_time.asc())
        .first()
    )
    if not schedule:
        return {"ok": False, "message": "No active medicine schedule found"}

    log = MedicationLog(
        schedule_id=schedule.id,
        scheduled_at=datetime.utcnow().replace(second=0, microsecond=0),
        status=LogStatus.PENDING,
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    message = (
        f"TEST Reminder: **{schedule.medicine_name}** ({schedule.dosage}) - {schedule.instruction}.\n"
        "Please use buttons below to mark Taken/Skipped."
    )
    await send_medicine_notification(log.id, message)
    medication_notifications_total.inc()
    return {"ok": True, "message": "Test medicine notification sent", "log_id": log.id}


@app.post("/test/notify/event")
async def test_event_notification(event_type: EventType = EventType.LFT):
    await send_event_notification(f"TEST Event Reminder: {event_type.value.replace('_', ' ').title()}")
    event_notifications_total.labels(event_type=event_type.value).inc()
    return {"ok": True, "message": f"Test {event_type.value} notification sent"}


@app.post("/admin/medications/reset-to-prescription")
def reset_medications_to_prescription(db: Session = Depends(get_db)):
    reset_to_prescription_medications(db)
    meds = (
        db.query(MedicationSchedule)
        .filter(MedicationSchedule.is_active.is_(True))
        .order_by(MedicationSchedule.reminder_time.asc())
        .all()
    )
    return {
        "ok": True,
        "message": "Medication schedule reset to provided prescription (AMIKACIN excluded).",
        "count": len(meds),
    }
