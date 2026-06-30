from datetime import date, datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from dateutil.relativedelta import relativedelta
from sqlalchemy import and_
from zoneinfo import ZoneInfo

from app.config import settings
from app.database import SessionLocal
from app.discord_bot import send_event_notification, send_medicine_notification
from app.metrics import (
    event_notifications_total,
    medication_notifications_total,
    medication_responses_total,
)
from app.models import EventReminder, EventType, LogStatus, MedicationLog, MedicationSchedule

scheduler = AsyncIOScheduler(timezone=settings.timezone)


def _now_local() -> datetime:
    return datetime.now(ZoneInfo(settings.timezone))


async def medication_tick():
    now = _now_local()
    db = SessionLocal()
    try:
        schedules = db.query(MedicationSchedule).filter(MedicationSchedule.is_active.is_(True)).all()
        for schedule in schedules:
            rt = schedule.reminder_time
            if rt.hour != now.hour or rt.minute != now.minute:
                continue

            scheduled_at = now.replace(second=0, microsecond=0)
            existing = (
                db.query(MedicationLog)
                .filter(
                    and_(
                        MedicationLog.schedule_id == schedule.id,
                        MedicationLog.scheduled_at == scheduled_at,
                    )
                )
                .first()
            )
            if existing:
                continue

            log = MedicationLog(schedule_id=schedule.id, scheduled_at=scheduled_at, status=LogStatus.PENDING)
            db.add(log)
            db.commit()
            db.refresh(log)

            message = (
                f"Reminder: **{schedule.medicine_name}** ({schedule.dosage}) - {schedule.instruction}.\n"
                f"Scheduled at {schedule.reminder_time.strftime('%I:%M %p')}"
            )
            await send_medicine_notification(log.id, message)
            medication_notifications_total.inc()
    finally:
        db.close()


async def mark_missed_medications():
    now = _now_local().replace(tzinfo=None)
    db = SessionLocal()
    try:
        stale = (
            db.query(MedicationLog)
            .filter(
                and_(
                    MedicationLog.status == LogStatus.PENDING,
                    MedicationLog.scheduled_at < now - timedelta(hours=4),
                )
            )
            .all()
        )
        for log in stale:
            log.status = LogStatus.MISSED
            log.responded_at = now
            medication_responses_total.labels(status=LogStatus.MISSED.value).inc()
        db.commit()
    finally:
        db.close()


async def escalate_pending_medications():
    now_local = _now_local().replace(tzinfo=None)
    db = SessionLocal()
    try:
        pending = (
            db.query(MedicationLog)
            .join(MedicationSchedule, MedicationSchedule.id == MedicationLog.schedule_id)
            .filter(
                and_(
                    MedicationLog.status == LogStatus.PENDING,
                    MedicationLog.scheduled_at <= now_local - timedelta(minutes=30),
                    MedicationLog.escalation_count < 1,
                )
            )
            .all()
        )
        for log in pending:
            text = (
                f"Follow-up reminder: You have not responded for "
                f"**{log.schedule.medicine_name}** ({log.schedule.dosage}) scheduled at "
                f"{log.scheduled_at.strftime('%I:%M %p')}. Please mark Taken/Skipped."
            )
            await send_medicine_notification(log.id, text)
            log.escalation_count += 1
            log.escalated_at = now_local
            medication_notifications_total.inc()
        db.commit()
    finally:
        db.close()


async def event_tick():
    now = _now_local()
    if now.hour != settings.event_reminder_hour or now.minute != 0:
        return

    db = SessionLocal()
    try:
        for event_type, event_date in _events_for_day(now.date()):
            existing = (
                db.query(EventReminder)
                .filter(and_(EventReminder.event_type == event_type, EventReminder.event_date == event_date))
                .first()
            )
            if existing and existing.notified_at:
                continue

            if not existing:
                existing = EventReminder(event_type=event_type, event_date=event_date)
                db.add(existing)

            text = f"Upcoming {event_type.value.replace('_', ' ').title()}: {event_date.isoformat()}"
            await send_event_notification(text)
            existing.notified_at = now.replace(tzinfo=None)
            event_notifications_total.labels(event_type=event_type.value).inc()

        db.commit()
    finally:
        db.close()


def _events_for_day(today: date) -> list[tuple[EventType, date]]:
    events = []
    lft_start = date.fromisoformat(settings.lft_start_date)
    doctor_start = date.fromisoformat(settings.doctor_appointment_start_date)

    next_lft = lft_start
    while next_lft < today:
        next_lft += timedelta(days=15)
    if 0 <= (next_lft - today).days <= 1:
        events.append((EventType.LFT, next_lft))

    next_doc = doctor_start
    while next_doc < today:
        next_doc += relativedelta(months=1)
    if 0 <= (next_doc - today).days <= 2:
        events.append((EventType.DOCTOR_APPOINTMENT, next_doc))

    return events


def setup_scheduler():
    scheduler.add_job(medication_tick, "interval", minutes=1, id="medication_tick", replace_existing=True)
    scheduler.add_job(escalate_pending_medications, "interval", minutes=5, id="escalate_pending", replace_existing=True)
    scheduler.add_job(mark_missed_medications, "interval", minutes=30, id="mark_missed", replace_existing=True)
    scheduler.add_job(event_tick, "interval", minutes=1, id="event_tick", replace_existing=True)
    scheduler.start()
