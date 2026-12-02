"""Patient list, profile info, session timeline, diagnoses, care team + transfers, and (admins) deletion."""

from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import log_action
from app.database import get_db
from app.models import Diagnosis, Patient, Therapist, TherapistPatientAccess, TherapySession
from app.schemas import CareTeamEntryOut, DiagnosisIn, DiagnosisOut, PatientIn, PatientOut, SessionIn, SessionOut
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

DUPLICATE_MESSAGE = (
    "A patient with this name and date of birth already exists. If they are moving to you, "
    "ask their current therapist to transfer them instead of adding them again."
)


def find_duplicate(db: Session, patient_data: PatientIn, ignore_id: int | None = None) -> Patient | None:
    """Another visible patient with the same name (any case/spacing) and date of birth."""
    if patient_data.date_of_birth is None:
        return None
    query = select(Patient).where(
        func.lower(func.trim(Patient.name)) == patient_data.name.strip().lower(),
        Patient.date_of_birth == patient_data.date_of_birth,
        Patient.status.not_in(HIDDEN_STATUSES),
    )
    if ignore_id is not None:
        query = query.where(Patient.patient_id != ignore_id)
    return db.scalars(query.limit(1)).first()


@router.post("/patients", response_model=PatientOut, status_code=201)
def create_patient(
    patient_data: PatientIn,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    # Block duplicates: same name + date of birth (any therapist's patient). The fix is a transfer, not a copy.
    if find_duplicate(db, patient_data) is not None:
        log_action(db, therapist.therapist_id, None, "create_patient_duplicate_blocked", request)
        raise HTTPException(status_code=409, detail=DUPLICATE_MESSAGE)

    # create patient record
    patient = Patient(
        name=patient_data.name,
        date_of_birth=patient_data.date_of_birth,
        status=patient_data.status,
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
    access_level = require_patient_access(db, therapist.therapist_id, patient_id)
    log_action(db, therapist.therapist_id, patient_id, "view_patient", request)
    patient = db.get(Patient, patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return PatientOut.model_validate(patient).model_copy(update={"access_level": access_level})


@router.put("/patients/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: int,
    patient_data: PatientIn,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    """Correct the name, date of birth, or status (active / inactive). Needs full access."""
    require_patient_access(db, therapist.therapist_id, patient_id, write=True)
    if find_duplicate(db, patient_data, ignore_id=patient_id) is not None:
        raise HTTPException(status_code=409, detail="Another patient already has this name and date of birth.")
    patient = db.get(Patient, patient_id)
    patient.name, patient.date_of_birth, patient.status = patient_data.name, patient_data.date_of_birth, patient_data.status
    db.commit()
    db.refresh(patient)
    log_action(db, therapist.therapist_id, patient_id, "update_patient", request)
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


@router.post("/patients/{patient_id}/sessions", response_model=SessionOut, status_code=201)
def add_session(
    patient_id: int,
    body: SessionIn,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    """A session without a transcript (e.g. to keep your own summary, or to attach records to later)."""
    require_patient_access(db, therapist.therapist_id, patient_id, write=True)
    session = TherapySession(
        patient_id=patient_id, therapist_id=therapist.therapist_id,
        session_date=body.session_date, session_type=body.session_type, summary=body.summary,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    log_action(db, therapist.therapist_id, patient_id, "add_session", request)
    return session


@router.put("/patients/{patient_id}/sessions/{session_id}", response_model=SessionOut)
def update_session(
    patient_id: int,
    session_id: int,
    body: SessionIn,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    """Edit the date, type, or the therapist's own summary. (AI summaries are separate and unaffected.)"""
    require_patient_access(db, therapist.therapist_id, patient_id, write=True)
    session = db.get(TherapySession, session_id)
    if session is None or session.patient_id != patient_id:
        raise HTTPException(status_code=404, detail="Session not found.")
    session.session_date, session.session_type, session.summary = body.session_date, body.session_type, body.summary
    db.commit()
    db.refresh(session)
    log_action(db, therapist.therapist_id, patient_id, "update_session", request)
    return session


def get_patient_diagnosis(db: Session, patient_id: int, diagnosis_id: int) -> Diagnosis:
    diagnosis = db.get(Diagnosis, diagnosis_id)
    if diagnosis is None or diagnosis.patient_id != patient_id:
        raise HTTPException(status_code=404, detail="Diagnosis not found.")
    return diagnosis


@router.post("/patients/{patient_id}/diagnoses", response_model=DiagnosisOut, status_code=201)
def add_diagnosis(
    patient_id: int,
    body: DiagnosisIn,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    require_patient_access(db, therapist.therapist_id, patient_id, write=True)
    diagnosis = Diagnosis(patient_id=patient_id, diagnosed_by=therapist.therapist_id, **body.model_dump())
    db.add(diagnosis)
    db.commit()
    db.refresh(diagnosis)
    log_action(db, therapist.therapist_id, patient_id, "add_diagnosis", request)
    return diagnosis


@router.put("/patients/{patient_id}/diagnoses/{diagnosis_id}", response_model=DiagnosisOut)
def update_diagnosis(
    patient_id: int,
    diagnosis_id: int,
    body: DiagnosisIn,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    """E.g. mark a diagnosis resolved, or fix its code."""
    require_patient_access(db, therapist.therapist_id, patient_id, write=True)
    diagnosis = get_patient_diagnosis(db, patient_id, diagnosis_id)
    for field, value in body.model_dump().items():
        setattr(diagnosis, field, value)
    db.commit()
    db.refresh(diagnosis)
    log_action(db, therapist.therapist_id, patient_id, "update_diagnosis", request)
    return diagnosis


@router.delete("/patients/{patient_id}/diagnoses/{diagnosis_id}", status_code=204, response_class=Response)
def delete_diagnosis(
    patient_id: int,
    diagnosis_id: int,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    """For entries added by mistake. A diagnosis that no longer applies should be marked "resolved" instead."""
    require_patient_access(db, therapist.therapist_id, patient_id, write=True)
    db.delete(get_patient_diagnosis(db, patient_id, diagnosis_id))
    db.commit()
    log_action(db, therapist.therapist_id, patient_id, "delete_diagnosis", request)
    return Response(status_code=204)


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
    return [
        CareTeamEntryOut(name=t.name, assigned_at=a.assigned_at, ended_at=a.ended_at, access_level=a.access_level)
        for a, t in rows
    ]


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
    if new_therapist is None or new_therapist.therapist_id == therapist.therapist_id or new_therapist.deactivated_at:
        raise HTTPException(status_code=400, detail="Enter the email of another therapist who has an active account.")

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
