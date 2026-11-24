"""Therapist-private notes. Only the author can ever see their notes."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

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
):
    require_patient_access(db, therapist.therapist_id, patient_id)
    note = TherapistNote(therapist_id=therapist.therapist_id, patient_id=patient_id, note_text=body.note_text)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


# TODO (Backend, Week 5): add PUT /notes/{note_id} and DELETE /notes/{note_id}.
# Remember: check note.therapist_id == therapist.therapist_id before changing anything!

from fastapi import HTTPException

def get_own_note(db: Session, therapist: Therapist, note_id: int) -> TherapistNote:
    note = db.get(TherapistNote, note_id)
    if note is None or note.therapist_id != therapist.therapist_id:
        raise HTTPException(status_code=404, detail="Note not found.")  # same error either way: reveals nothing
    require_patient_access(db, therapist.therapist_id, note.patient_id)
    return note


@router.put("/notes/{note_id}", response_model=NoteOut)
def edit_note(note_id: int, body: NoteIn, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    note = get_own_note(db, therapist, note_id)
    note.note_text = body.note_text
    db.commit()
    db.refresh(note)
    return note


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(note_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    db.delete(get_own_note(db, therapist, note_id))
    db.commit()