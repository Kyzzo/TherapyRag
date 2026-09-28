"""Patient list, profile info, session timeline, diagnoses."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_action
from app.database import get_db
from app.models import Diagnosis, Patient, Therapist, TherapistPatientAccess, TherapySession
from app.schemas import DiagnosisOut, PatientOut, SessionOut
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
