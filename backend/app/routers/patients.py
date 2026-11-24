"""Patient list, profile info, session timeline, diagnoses."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_action
from app.database import get_db
from app.models import Diagnosis, Patient, Therapist, TherapistPatientAccess, TherapySession
from app.schemas import DiagnosisOut, PatientOut, PatientIn, SessionOut
from app.security import get_current_therapist, require_patient_access
from app.patient_deletion import delete_patient_rows
from app.rag.vector_store import delete_patient_chunks
from app.storage import delete_patient_files

router = APIRouter(tags=["Patients"])


@router.get("/patients", response_model=list[PatientOut])
def list_my_patients(db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    """Only patients currently assigned to the logged-in therapist."""
    return db.scalars(
        select(Patient)
        .join(TherapistPatientAccess, TherapistPatientAccess.patient_id == Patient.patient_id)
        .where(
            Patient.status != "Deleting",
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

@router.delete("/patients/{patient_id}", status_code=204, response_class=Response)
def delete_patient(
    patient_id: int,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    if therapist.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")
    
    patient = db.scalar(
        select(Patient)
        .where(Patient.patient_id == patient_id)
        .with_for_update()
    )

    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")

    # record cleanup is underway
    patient.status = "Deleting"
    db.commit()

    try:
        delete_patient_files(patient_id)
        delete_patient_chunks(patient_id)
        delete_patient_rows(db, patient_id)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return Response(status_code=204)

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
