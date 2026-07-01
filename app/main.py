import asyncio
from datetime import datetime, timedelta

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.responses import Response

from app.config import settings
from app.database import Base, SessionLocal, engine, get_db
from app.discord_bot import discord_client, send_event_notification, send_medicine_notification
from app.lab_parser import parse_lft_pdf
from app.metrics import event_notifications_total, medication_notifications_total, medication_responses_total
from app.models import (
    EventType,
    LabReport,
    LogStatus,
    MedicationDoseChange,
    MedicationLog,
    MedicationSchedule,
    MedicineTime,
    VitalReading,
)
from app.schemas import (
    LabReportCreate,
    LabReportRead,
    MedicationScheduleUpdate,
    SamsungHealthBatchIngest,
    SamsungHealthVitalIngest,
    VitalReadingCreate,
    VitalReadingRead,
)
from app.scheduler import setup_scheduler
from app.seed import reset_to_prescription_medications, seed_default_medications

app = FastAPI(title="Health Discord Agent")


def _start_discord_bot():
    if settings.discord_bot_token:
        asyncio.create_task(discord_client.start(settings.discord_bot_token))


def _apply_lightweight_schema_updates():
    # This keeps existing deployments working without a full Alembic migration setup.
    with engine.begin() as conn:
        conn.execute(
            text(
                "ALTER TABLE medication_logs "
                "ADD COLUMN IF NOT EXISTS escalation_count INTEGER DEFAULT 0"
            )
        )
        conn.execute(
            text(
                "ALTER TABLE medication_logs "
                "ADD COLUMN IF NOT EXISTS escalated_at TIMESTAMP NULL"
            )
        )
        conn.execute(text("ALTER TABLE lab_reports ADD COLUMN IF NOT EXISTS bilirubin_direct DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE lab_reports ADD COLUMN IF NOT EXISTS bilirubin_indirect DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE lab_reports ADD COLUMN IF NOT EXISTS total_proteins DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE lab_reports ADD COLUMN IF NOT EXISTS albumin DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE lab_reports ADD COLUMN IF NOT EXISTS globulin DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE lab_reports ADD COLUMN IF NOT EXISTS alb_glob_ratio DOUBLE PRECISION"))
        conn.execute(text("ALTER TABLE vital_readings ADD COLUMN IF NOT EXISTS source VARCHAR(60) DEFAULT 'manual'"))
        conn.execute(text("ALTER TABLE vital_readings ADD COLUMN IF NOT EXISTS device VARCHAR(120)"))
        conn.execute(text("ALTER TABLE vital_readings ADD COLUMN IF NOT EXISTS external_id VARCHAR(120)"))
        conn.execute(text("ALTER TABLE vital_readings ADD COLUMN IF NOT EXISTS steps INTEGER"))
        conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_vital_readings_external_id "
                "ON vital_readings (external_id) WHERE external_id IS NOT NULL"
            )
        )
        # Convert recorded_at to TIMESTAMPTZ so Grafana displays correct IST times
        conn.execute(
            text(
                "ALTER TABLE vital_readings "
                "ALTER COLUMN recorded_at TYPE TIMESTAMPTZ "
                "USING recorded_at AT TIME ZONE 'UTC'"
            )
        )


def _require_ingest_api_key(x_api_key: str = Header(default="", alias="X-API-Key")):
    if not settings.ingest_api_key:
        raise HTTPException(status_code=500, detail="INGEST_API_KEY is not configured")
    if x_api_key != settings.ingest_api_key:
        raise HTTPException(status_code=401, detail="Unauthorized ingestion request")


@app.on_event("startup")
async def on_startup():
    Base.metadata.create_all(bind=engine)
    _apply_lightweight_schema_updates()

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
            "lab_upload": "/lab-reports/upload",
            "vitals": "/vitals",
            "samsung_health_ingest": "/integrations/samsung-health/vitals",
            "health_connect_batch_ingest": "/integrations/health-connect/vitals/batch",
            "adherence": "/adherence/summary",
            "dose_change_history": "/medication-dose-changes",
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


@app.post("/lab-reports/upload", response_model=LabReportRead)
async def upload_and_parse_lab_report(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF lab reports are supported right now.")

    contents = await file.read()
    try:
        parsed = parse_lft_pdf(contents)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to parse lab report: {exc}") from exc
    report = LabReport(**parsed.model_dump())
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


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


@app.post("/integrations/samsung-health/vitals", response_model=VitalReadingRead)
def ingest_samsung_health_vitals(
    payload: SamsungHealthVitalIngest,
    _auth: None = Depends(_require_ingest_api_key),
    db: Session = Depends(get_db),
):
    if payload.external_id:
        existing = db.query(VitalReading).filter(VitalReading.external_id == payload.external_id).first()
        if existing:
            return existing

    merged_notes = payload.notes or ""
    source_note = f"source={payload.source}"
    if payload.device:
        source_note = f"{source_note}, device={payload.device}"
    merged_notes = f"{source_note}; {merged_notes}".strip("; ").strip()

    vital = VitalReading(
        recorded_at=payload.recorded_at,
        pulse=payload.pulse,
        systolic_bp=payload.systolic_bp,
        diastolic_bp=payload.diastolic_bp,
        weight_kg=payload.weight_kg,
        spo2=payload.spo2,
        steps=payload.steps,
        source=payload.source,
        device=payload.device,
        external_id=payload.external_id,
        notes=merged_notes,
    )
    db.add(vital)
    db.commit()
    db.refresh(vital)
    return vital


@app.post("/integrations/health-connect/vitals/batch")
def ingest_health_connect_batch(
    payload: SamsungHealthBatchIngest,
    _auth: None = Depends(_require_ingest_api_key),
    db: Session = Depends(get_db),
):
    inserted = 0
    duplicates = 0
    seen_external_ids: set[str] = set()
    for item in payload.records:
        if item.external_id:
            if item.external_id in seen_external_ids:
                duplicates += 1
                continue
            existing = db.query(VitalReading).filter(VitalReading.external_id == item.external_id).first()
            if existing:
                duplicates += 1
                continue
            seen_external_ids.add(item.external_id)

        notes = item.notes or ""
        source_note = f"source={item.source}"
        if item.device:
            source_note = f"{source_note}, device={item.device}"
        notes = f"{source_note}; {notes}".strip("; ").strip()

        db.add(
            VitalReading(
                external_id=item.external_id,
                recorded_at=item.recorded_at,
                pulse=item.pulse,
                systolic_bp=item.systolic_bp,
                diastolic_bp=item.diastolic_bp,
                weight_kg=item.weight_kg,
                spo2=item.spo2,
                steps=item.steps,
                source=item.source,
                device=item.device,
                notes=notes,
            )
        )
        inserted += 1

    db.commit()
    return {"ok": True, "inserted": inserted, "duplicates": duplicates}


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
            "id": med.id,
            "medicine_name": med.medicine_name,
            "dosage": med.dosage,
            "instruction": med.instruction,
            "slot": med.slot.value,
            "reminder_time": med.reminder_time.strftime("%H:%M"),
        }
        for med in meds
    ]


@app.patch("/medication-schedules/{schedule_id}")
def update_medication_schedule(
    schedule_id: int,
    payload: MedicationScheduleUpdate,
    db: Session = Depends(get_db),
):
    old_schedule = db.get(MedicationSchedule, schedule_id)
    if not old_schedule or not old_schedule.is_active:
        raise HTTPException(status_code=404, detail="Active medication schedule not found")

    old_schedule.is_active = False
    db.add(old_schedule)
    db.flush()

    slot = old_schedule.slot
    if payload.slot:
        try:
            slot = MedicineTime(payload.slot.upper())
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail="slot must be one of PRE_BREAKFAST, POST_BREAKFAST, POST_LUNCH, POST_DINNER",
            ) from exc

    parsed_time = old_schedule.reminder_time
    if payload.reminder_time:
        try:
            parsed_time = datetime.strptime(payload.reminder_time, "%H:%M").time()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="reminder_time must be HH:MM (24-hour)") from exc

    new_schedule = MedicationSchedule(
        medicine_name=payload.medicine_name or old_schedule.medicine_name,
        dosage=payload.dosage or old_schedule.dosage,
        instruction=payload.instruction or old_schedule.instruction,
        slot=slot,
        reminder_time=parsed_time,
        is_active=True,
    )
    db.add(new_schedule)
    db.flush()

    db.add(
        MedicationDoseChange(
            old_schedule_id=old_schedule.id,
            new_schedule_id=new_schedule.id,
            reason=payload.reason,
        )
    )
    db.commit()
    return {"ok": True, "message": "Medication schedule updated with dose-change history"}


@app.get("/medication-dose-changes")
def list_dose_changes(db: Session = Depends(get_db)):
    changes = db.query(MedicationDoseChange).order_by(MedicationDoseChange.changed_at.desc()).limit(200).all()
    return [
        {
            "changed_at": change.changed_at.isoformat(),
            "reason": change.reason,
            "old": {
                "schedule_id": change.old_schedule_id,
                "medicine_name": change.old_schedule.medicine_name,
                "dosage": change.old_schedule.dosage,
                "instruction": change.old_schedule.instruction,
                "slot": change.old_schedule.slot.value,
                "reminder_time": change.old_schedule.reminder_time.strftime("%H:%M"),
            },
            "new": {
                "schedule_id": change.new_schedule_id,
                "medicine_name": change.new_schedule.medicine_name,
                "dosage": change.new_schedule.dosage,
                "instruction": change.new_schedule.instruction,
                "slot": change.new_schedule.slot.value,
                "reminder_time": change.new_schedule.reminder_time.strftime("%H:%M"),
            },
        }
        for change in changes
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


@app.get("/adherence/summary")
def adherence_summary(days: int = 30, db: Session = Depends(get_db)):
    if days < 1 or days > 365:
        raise HTTPException(status_code=400, detail="days must be between 1 and 365")

    since = datetime.utcnow() - timedelta(days=days)
    logs = db.query(MedicationLog).filter(MedicationLog.scheduled_at >= since).all()
    if not logs:
        return {"days": days, "total_logs": 0, "adherence_percent": 0.0, "streak_days": 0, "daily": []}

    taken = sum(1 for log in logs if log.status == LogStatus.TAKEN)
    adherence_percent = round((taken / len(logs)) * 100, 2)

    daily_map: dict[str, dict[str, int]] = {}
    for log in logs:
        key = log.scheduled_at.date().isoformat()
        if key not in daily_map:
            daily_map[key] = {"taken": 0, "scheduled": 0}
        daily_map[key]["scheduled"] += 1
        if log.status == LogStatus.TAKEN:
            daily_map[key]["taken"] += 1

    streak_days = 0
    for day in sorted(daily_map.keys(), reverse=True):
        day_stats = daily_map[day]
        if day_stats["scheduled"] > 0 and day_stats["taken"] == day_stats["scheduled"]:
            streak_days += 1
            continue
        break

    daily = [
        {
            "date": day,
            "taken": stats["taken"],
            "scheduled": stats["scheduled"],
            "adherence_percent": round((stats["taken"] / stats["scheduled"]) * 100, 2) if stats["scheduled"] else 0.0,
        }
        for day, stats in sorted(daily_map.items())
    ]

    return {
        "days": days,
        "total_logs": len(logs),
        "taken_logs": taken,
        "adherence_percent": adherence_percent,
        "streak_days": streak_days,
        "daily": daily,
    }


@app.get("/safety-checks")
def safety_checks(db: Session = Depends(get_db)):
    latest = db.query(VitalReading).order_by(VitalReading.recorded_at.desc()).first()
    if not latest:
        return {"ok": True, "alerts": [], "message": "No vitals yet"}

    alerts: list[str] = []
    if latest.spo2 is not None and latest.spo2 < 94:
        alerts.append(f"Low SpO2 detected: {latest.spo2}")
    if latest.systolic_bp is not None and latest.systolic_bp > 140:
        alerts.append(f"High systolic BP detected: {latest.systolic_bp}")
    if latest.diastolic_bp is not None and latest.diastolic_bp > 90:
        alerts.append(f"High diastolic BP detected: {latest.diastolic_bp}")
    if latest.pulse is not None and (latest.pulse > 110 or latest.pulse < 50):
        alerts.append(f"Out-of-range pulse detected: {latest.pulse}")

    return {
        "ok": len(alerts) == 0,
        "recorded_at": latest.recorded_at.isoformat(),
        "alerts": alerts,
    }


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
