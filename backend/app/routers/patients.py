"""Patient list, profile info, session timeline, diagnoses, care team + transfers, and (admins) deletion."""

from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import log_action
from app.database import get_db
from app.models import Diagnosis, Patient, Therapist, TherapistPatientAccess, TherapySession
from app.schemas import CareTeamEntryOut, DiagnosisOut, PatientOut, PatientIn, SessionOut
from app.security import get_current_therapist, require_patient_access
from app.patient_deletion import DELETED, DELETING, HIDDEN_STATUSES, delete_patient_rows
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
            Patient.status.not_in(HIDDEN_STATUSES),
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
    # Block duplicates: same name + date of birth (any therapist's patient). The fix is a transfer, not a copy.
    if patient_data.date_of_birth is not None:
        duplicate = db.scalar(
            select(Patient).where(
                func.lower(func.trim(Patient.name)) == patient_data.name.strip().lower(),
                Patient.date_of_birth == patient_data.date_of_birth,
                Patient.status.not_in(HIDDEN_STATUSES),
            )
        )
        if duplicate is not None:
            log_action(db, therapist.therapist_id, None, "create_patient_duplicate_blocked", request)
            raise HTTPException(
                status_code=409,
                detail="A patient with this name and date of birth already exists. If they are moving to you, "
                "ask their current therapist to transfer them instead of adding them again.",
            )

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
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    """
    Admins only. Erases the patient's records, files, and search chunks; keeps an anonymized tombstone row
    so the audit log (including this deletion) survives. See app/patient_deletion.py.
    If cleanup fails part-way, the patient stays hidden in "Deleting" status and calling this again finishes it.
    """
    if therapist.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")

    patient = db.scalar(select(Patient).where(Patient.patient_id == patient_id).with_for_update())
    if patient is None or patient.status == DELETED:
        raise HTTPException(status_code=404, detail="Patient not found.")

    # Hide the patient right away (committed), so nobody uses half-deleted data while cleanup runs.
    patient.status = DELETING
    db.commit()
    log_action(db, therapist.therapist_id, patient_id, "delete_patient_started", request)

    try:
        delete_patient_files(patient_id)
        delete_patient_chunks(patient_id)
        delete_patient_rows(db, patient_id)
        db.commit()
    except Exception:
        db.rollback()  # status stays "Deleting": hidden, and retrying this endpoint finishes the job
        raise

    log_action(db, therapist.therapist_id, patient_id, "delete_patient", request)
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


@router.get("/patients/{patient_id}/care-team", response_model=list[CareTeamEntryOut])
def get_care_team(patient_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    """Current and previous therapists, oldest first (ended_at empty = still assigned)."""
    require_patient_access(db, therapist.therapist_id, patient_id)
    rows = db.execute(
        select(TherapistPatientAccess, Therapist)
        .join(Therapist, Therapist.therapist_id == TherapistPatientAccess.therapist_id)
        .where(TherapistPatientAccess.patient_id == patient_id)
        .order_by(TherapistPatientAccess.access_id)
    ).all()
    return [CareTeamEntryOut(name=t.name, assigned_at=a.assigned_at, ended_at=a.ended_at) for a, t in rows]


@router.post("/patients/{patient_id}/transfer")
def transfer_patient(
    patient_id: int,
    request: Request,
    email: str = Body(embed=True, max_length=200),
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    """
    Hands the patient to another therapist (found by email). The current therapist's access is ENDED,
    not deleted, so the care-team history is kept; their private notes stay private to them.
    """
    require_patient_access(db, therapist.therapist_id, patient_id, write=True)
    new_therapist = db.scalar(select(Therapist).where(func.lower(Therapist.email) == email.strip().lower()))
    if new_therapist is None or new_therapist.therapist_id == therapist.therapist_id:
        raise HTTPException(status_code=400, detail="Enter the email of another therapist who has an account.")

    already = db.scalar(
        select(TherapistPatientAccess).where(
            TherapistPatientAccess.therapist_id == new_therapist.therapist_id,
            TherapistPatientAccess.patient_id == patient_id,
            TherapistPatientAccess.ended_at.is_(None),
        )
    )
    db.query(TherapistPatientAccess).filter_by(
        therapist_id=therapist.therapist_id, patient_id=patient_id, ended_at=None
    ).update({"ended_at": datetime.now(timezone.utc)})
    if already is None:  # don't add a second active row if they already share this patient
        db.add(TherapistPatientAccess(therapist_id=new_therapist.therapist_id, patient_id=patient_id))
    db.commit()
    log_action(db, therapist.therapist_id, patient_id, "transfer_patient", request)
    return {"ok": True}
