"""
The most important tests in the project: can a therapist ONLY reach their own patients?

These use a temporary in-memory database, so they run without Docker.
Run from backend/:   pytest
"""

from datetime import datetime

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Patient, Therapist, TherapistPatientAccess
from app.security import create_access_token, hash_password, require_patient_access, verify_password


@pytest.fixture
def db():
    engine = create_engine("sqlite://")  # throwaway database in memory
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture
def two_therapists_two_patients(db):
    therapist_a = Therapist(name="A", email="a@test.dev", password_hash="x")
    therapist_b = Therapist(name="B", email="b@test.dev", password_hash="x")
    patient_1 = Patient(name="Patient One")
    patient_2 = Patient(name="Patient Two")
    db.add_all([therapist_a, therapist_b, patient_1, patient_2])
    db.flush()
    db.add(TherapistPatientAccess(therapist_id=therapist_a.therapist_id, patient_id=patient_1.patient_id))
    db.add(TherapistPatientAccess(therapist_id=therapist_b.therapist_id, patient_id=patient_2.patient_id))
    db.commit()
    return therapist_a, therapist_b, patient_1, patient_2


def test_therapist_can_access_own_patient(db, two_therapists_two_patients):
    therapist_a, _, patient_1, _ = two_therapists_two_patients
    require_patient_access(db, therapist_a.therapist_id, patient_1.patient_id)  # should NOT raise


def test_therapist_cannot_access_other_therapists_patient(db, two_therapists_two_patients):
    therapist_a, _, _, patient_2 = two_therapists_two_patients
    with pytest.raises(HTTPException) as error:
        require_patient_access(db, therapist_a.therapist_id, patient_2.patient_id)
    assert error.value.status_code == 403


def test_ended_access_is_blocked(db, two_therapists_two_patients):
    therapist_a, _, patient_1, _ = two_therapists_two_patients
    access = db.query(TherapistPatientAccess).filter_by(therapist_id=therapist_a.therapist_id).one()
    access.ended_at = datetime.now()  # e.g. patient transferred to another therapist
    db.commit()
    with pytest.raises(HTTPException):
        require_patient_access(db, therapist_a.therapist_id, patient_1.patient_id)


def test_password_hashing():
    hashed = hash_password("secret123")
    assert hashed != "secret123"  # never stored as plain text
    assert verify_password("secret123", hashed)
    assert not verify_password("wrong", hashed)


def test_token_is_created():
    assert isinstance(create_access_token(1), str)
