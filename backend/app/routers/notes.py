"""Therapist-private notes. Only the author can ever see their notes. Adding, editing and deleting are audited."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_action
from app.database import get_db
from app.models import Therapist, TherapistNote
from app.schemas import NoteIn, NoteOut
from app.security import get_current_therapist, require_patient_access

router = APIRouter(tags=["Therapist Notes"])


@router.get("/patients/{patient_id}/notes", response_model=list[NoteOut])
def list_my_notes(patient_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    require_patient_access(db, therapist.therapist_id, patient_id)
    return db.scalars(
        select(TherapistNote)
        .where(TherapistNote.patient_id == patient_id, TherapistNote.therapist_id == therapist.therapist_id)
        .order_by(TherapistNote.created_at.desc())
    ).all()


@router.post("/patients/{patient_id}/notes", response_model=NoteOut)
def add_note(
    patient_id: int,
    body: NoteIn,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
    request: Request = None,  # last, so tests can call these with (id, body, db, therapist)
):
    require_patient_access(db, therapist.therapist_id, patient_id)
    note = TherapistNote(therapist_id=therapist.therapist_id, patient_id=patient_id, note_text=body.note_text)
    db.add(note)
    db.commit()
    db.refresh(note)
    log_action(db, therapist.therapist_id, patient_id, "add_note", request)
    return note


def get_own_note(db: Session, therapist: Therapist, note_id: int) -> TherapistNote:
    """The note, if it's this therapist's. Someone else's note looks the same as a missing one (reveals nothing)."""
    note = db.get(TherapistNote, note_id)
    if note is None or note.therapist_id != therapist.therapist_id:
        raise HTTPException(status_code=404, detail="Note not found.")
    require_patient_access(db, therapist.therapist_id, note.patient_id)  # e.g. lost access after a transfer
    return note


@router.put("/notes/{note_id}", response_model=NoteOut)
def edit_note(
    note_id: int,
    body: NoteIn,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
    request: Request = None,  # last, so tests can call these with (id, body, db, therapist)
):
    note = get_own_note(db, therapist, note_id)
    note.note_text = body.note_text
    db.commit()
    db.refresh(note)
    log_action(db, therapist.therapist_id, note.patient_id, "edit_note", request)
    return note


@router.delete("/notes/{note_id}", status_code=204, response_class=Response)
def delete_note(
    note_id: int,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
    request: Request = None,
):
    note = get_own_note(db, therapist, note_id)
    patient_id = note.patient_id
    db.delete(note)
    db.commit()
    log_action(db, therapist.therapist_id, patient_id, "delete_note", request)
    return Response(status_code=204)
