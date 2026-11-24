"""Patient list, profile info, session timeline, diagnoses."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_action
from app.database import get_db
from app.models import Diagnosis, Patient, Therapist, TherapistPatientAccess, TherapySession
from app.schemas import DiagnosisOut, PatientOut, PatientIn, SessionOut
from app.security import get_current_therapist, require_patient_access

router = APIRouter(tags=["Patients"])


@router.get("/patients", response_model=list[PatientOut])
def list_my_patients(db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    """Only patients currently assigned to the logged-in therapist."""
    return db.scalars(
        select(Patient)
        .join(TherapistPatientAccess, TherapistPatientAccess.patient_id == Patient.patient_id)
        .where(
            TherapistPatientAccess.therapist_id == therapist.therapist_id,
            TherapistPatientAccess.ended_at.is_(None),
        )
        .order_by(Patient.name)
    ).all()

@router.post("/patients", response_model=PatientOut, status_code=201)
def create_patient(
    patient_data: PatientIn,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    # create patient record
    patient = Patient(
        name=patient_data.name.strip(),
        date_of_birth=patient_data.date_of_birth,
        status=patient_data.status.strip(),
    )
    db.add(patient)
    db.flush() # assigns patient id before committing

    # give therapist access to new patient (logged in therapist)
    access = TherapistPatientAccess(
        therapist_id=therapist.therapist_id,
        patient_id=patient.patient_id,
        access_level="full",
    )
    db.add(access)

    # save both records
    try:
        db.commit()
        db.refresh(patient)
    except Exception:
        db.rollback()
        raise

    log_action(
        db,
        therapist.therapist_id,
        patient.patient_id,
        "create_patient",
        request,
    )

    return patient

@router.get("/patients/{patient_id}", response_model=PatientOut)
def get_patient(
    patient_id: int,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    require_patient_access(db, therapist.therapist_id, patient_id)
    log_action(db, therapist.therapist_id, patient_id, "view_patient", request)
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return patient


@router.get("/patients/{patient_id}/sessions", response_model=list[SessionOut])
def get_session_timeline(patient_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    require_patient_access(db, therapist.therapist_id, patient_id)
    return db.scalars(
        select(TherapySession)
        .where(TherapySession.patient_id == patient_id)
        .order_by(TherapySession.session_date.desc())
    ).all()


@router.get("/patients/{patient_id}/diagnoses", response_model=list[DiagnosisOut])
def get_diagnoses(patient_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    require_patient_access(db, therapist.therapist_id, patient_id)
    return db.scalars(
        select(Diagnosis).where(Diagnosis.patient_id == patient_id).order_by(Diagnosis.diagnosis_date.desc())
    ).all()

from datetime import datetime

from fastapi import Body
from sqlalchemy import func


@router.get("/patients/{patient_id}/care-team")
def get_care_team(patient_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    require_patient_access(db, therapist.therapist_id, patient_id)
    rows = db.execute(
        select(TherapistPatientAccess, Therapist)
        .join(Therapist, Therapist.therapist_id == TherapistPatientAccess.therapist_id)
        .where(TherapistPatientAccess.patient_id == patient_id)
        .order_by(TherapistPatientAccess.access_id)
    ).all()
    return [{"name": t.name, "assigned_at": a.assigned_at, "ended_at": a.ended_at} for a, t in rows]


@router.post("/patients/{patient_id}/transfer")
def transfer_patient(
    patient_id: int,
    request: Request,
    email: str = Body(embed=True),
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    require_patient_access(db, therapist.therapist_id, patient_id)
    new_therapist = db.scalar(select(Therapist).where(func.lower(Therapist.email) == email.strip().lower()))
    if new_therapist is None or new_therapist.therapist_id == therapist.therapist_id:
        raise HTTPException(status_code=400, detail="Enter the email of another therapist who has signed in before.")

    db.query(TherapistPatientAccess).filter_by(
        therapist_id=therapist.therapist_id, patient_id=patient_id, ended_at=None
    ).update({"ended_at": datetime.now()})
    db.add(TherapistPatientAccess(therapist_id=new_therapist.therapist_id, patient_id=patient_id))
    db.commit()
    log_action(db, therapist.therapist_id, patient_id, "transfer_patient", request)
    return {"ok": True}