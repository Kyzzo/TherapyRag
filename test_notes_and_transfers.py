import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Patient, Therapist, TherapistPatientAccess
from app.routers import notes, patients
from app.schemas import NoteIn
from app.security import require_patient_access


@pytest.fixture
def setup():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    db = Session(engine)
    a, b, alex = Therapist(name="Dr. A", email="a@test.dev"), Therapist(name="Dr. B", email="b@test.dev"), Patient(name="Alex")
    db.add_all([a, b, alex])
    db.flush()
    db.add(TherapistPatientAccess(therapist_id=a.therapist_id, patient_id=alex.patient_id))
    db.commit()
    return db, a, b, alex


def test_author_can_edit_and_delete_note(setup):
    db, a, _, alex = setup
    note = notes.add_note(alex.patient_id, NoteIn(note_text="v1"), db, a)
    assert notes.edit_note(note.note_id, NoteIn(note_text="v2"), db, a).note_text == "v2"
    notes.delete_note(note.note_id, db, a)
    assert notes.list_my_notes(alex.patient_id, db, a) == []


def test_other_therapist_cannot_touch_note(setup):
    db, a, b, alex = setup
    note = notes.add_note(alex.patient_id, NoteIn(note_text="private"), db, a)
    with pytest.raises(HTTPException):
        notes.edit_note(note.note_id, NoteIn(note_text="hacked"), db, b)
    with pytest.raises(HTTPException):
        notes.delete_note(note.note_id, db, b)


def test_transfer_moves_access_and_keeps_history(setup):
    db, a, b, alex = setup
    patients.transfer_patient(alex.patient_id, None, "B@test.dev", db, a)
    require_patient_access(db, b.therapist_id, alex.patient_id)
    with pytest.raises(HTTPException):
        require_patient_access(db, a.therapist_id, alex.patient_id)
    history = patients.get_care_team(alex.patient_id, db, b)
    assert [(h["name"], h["ended_at"] is None) for h in history] == [("Dr. A", False), ("Dr. B", True)]


def test_bad_transfers_are_rejected(setup):
    db, a, b, alex = setup
    for email, who in [("nobody@test.dev", a), ("a@test.dev", a), ("b@test.dev", b)]:
        with pytest.raises(HTTPException):
            patients.transfer_patient(alex.patient_id, None, email, db, who)
    require_patient_access(db, a.therapist_id, alex.patient_id)