from datetime import time

from sqlalchemy.orm import Session

from app.models import MedicationSchedule, MedicineTime


DEFAULT_MEDICATIONS = [
    {
        "medicine_name": "ESMOCOOL",
        "dosage": "1 capsule",
        "instruction": "On empty stomach",
        "slot": MedicineTime.PRE_BREAKFAST,
        "reminder_time": time(8, 0),
    },
    {
        "medicine_name": "Moxifloxacin",
        "dosage": "400 mg",
        "instruction": "After breakfast",
        "slot": MedicineTime.POST_BREAKFAST,
        "reminder_time": time(9, 0),
    },
    {
        "medicine_name": "Solonex",
        "dosage": "300 mg",
        "instruction": "After breakfast",
        "slot": MedicineTime.POST_BREAKFAST,
        "reminder_time": time(9, 0),
    },
    {
        "medicine_name": "LIV 52",
        "dosage": "1 tablet",
        "instruction": "After breakfast",
        "slot": MedicineTime.POST_BREAKFAST,
        "reminder_time": time(9, 0),
    },
    {
        "medicine_name": "Combutol",
        "dosage": "1200 mg",
        "instruction": "After lunch",
        "slot": MedicineTime.POST_LUNCH,
        "reminder_time": time(14, 0),
    },
    {
        "medicine_name": "LIV 52",
        "dosage": "1 tablet",
        "instruction": "After lunch",
        "slot": MedicineTime.POST_LUNCH,
        "reminder_time": time(14, 0),
    },
    {
        "medicine_name": "LIV 52",
        "dosage": "1 tablet",
        "instruction": "After dinner",
        "slot": MedicineTime.POST_DINNER,
        "reminder_time": time(22, 0),
    },
]


def seed_default_medications(db: Session) -> None:
    count = db.query(MedicationSchedule).count()
    if count > 0:
        return

    for item in DEFAULT_MEDICATIONS:
        db.add(MedicationSchedule(**item))
    db.commit()


def reset_to_prescription_medications(db: Session) -> None:
    db.query(MedicationSchedule).filter(MedicationSchedule.is_active.is_(True)).update(
        {"is_active": False},
        synchronize_session=False,
    )
    db.commit()
    for item in DEFAULT_MEDICATIONS:
        db.add(MedicationSchedule(**item))
    db.commit()
