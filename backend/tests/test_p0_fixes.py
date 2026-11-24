"""
Through the real API routes (in-memory SQLite; file storage, search, and sign-in faked):
duplicate patients, dated uploads + sessions, patient deletion keeps the audit trail,
transfers, and note privacy.
"""

from datetime import date, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.models import AuditLog, Document, Patient, Therapist, TherapistNote, TherapistPatientAccess, TherapySession
from app.routers import documents, notes, patients
from app.security import get_current_therapist


@pytest.fixture
def setup(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = Session(engine)
    admin = Therapist(name="Admin", email="admin@test.dev", role="admin")
    a = Therapist(name="Dr. A", email="a@test.dev")
    b = Therapist(name="Dr. B", email="b@test.dev")
    alex = Patient(name="Alex Rivera", date_of_birth=date(1994, 3, 14))
    db.add_all([admin, a, b, alex])
    db.flush()
    db.add_all([
        TherapistPatientAccess(therapist_id=a.therapist_id, patient_id=alex.patient_id),
        TherapistPatientAccess(therapist_id=admin.therapist_id, patient_id=alex.patient_id),
    ])
    db.commit()

    app = FastAPI()
    for router in (patients.router, documents.router, notes.router):
        app.include_router(router)
    app.dependency_overrides[get_db] = lambda: db
    who = {"id": a.therapist_id}
    app.dependency_overrides[get_current_therapist] = lambda: db.get(Therapist, who["id"])

    # No real file storage, ingestion, or Qdrant in these tests
    monkeypatch.setattr(documents.storage, "save_file", lambda path, data: None)
    monkeypatch.setattr(documents, "ingest_document_in_background", lambda document_id: None)
    cleanup = {"files": 0, "chunks": 0, "fail": False}

    def fake_delete_files(patient_id):
        if cleanup["fail"]:
            raise RuntimeError("storage is down")
        cleanup["files"] += 1

    monkeypatch.setattr(patients, "delete_patient_files", fake_delete_files)
    monkeypatch.setattr(patients, "delete_patient_chunks", lambda patient_id: cleanup.__setitem__("chunks", cleanup["chunks"] + 1))
    ids = {"admin": admin.therapist_id, "a": a.therapist_id, "b": b.therapist_id, "alex": alex.patient_id}
    yield TestClient(app), db, who, ids, cleanup
    db.close()


def upload(client, patient_id, **form):
    return client.post(
        f"/patients/{patient_id}/documents",
        files={"file": ("session.txt", b"Patient reports better sleep.", "text/plain")},
        data={k: str(v) for k, v in form.items()},
    )


# ---------- Duplicate patients ----------

def test_duplicate_patient_is_blocked_and_logged(setup):
    client, db, who, ids, _ = setup
    who["id"] = ids["b"]  # even a therapist who can't see Alex is told to ask for a transfer
    response = client.post("/patients", json={"name": "  alex rivera ", "date_of_birth": "1994-03-14", "status": "active"})
    assert response.status_code == 409
    assert "transfer" in response.json()["detail"]
    assert db.scalar(select(AuditLog).where(AuditLog.action == "create_patient_duplicate_blocked")) is not None


def test_same_name_different_birth_date_is_allowed(setup):
    client, *_ = setup
    response = client.post("/patients", json={"name": "Alex Rivera", "date_of_birth": "2001-01-01", "status": "active"})
    assert response.status_code == 201


# ---------- Dated uploads + sessions ----------

def test_transcript_upload_gets_its_record_date_and_a_session(setup):
    client, db, _, ids, _ = setup
    response = upload(client, ids["alex"], document_type="session_transcript", document_date="2026-09-05")
    assert response.status_code == 200
    body = response.json()
    assert body["document_date"] == "2026-09-05"
    session = db.get(TherapySession, body["session_id"])
    assert session.patient_id == ids["alex"] and session.session_date == date(2026, 9, 5)
    assert [s["session_date"] for s in client.get(f"/patients/{ids['alex']}/sessions").json()] == ["2026-09-05"]


def test_non_transcript_upload_keeps_its_date_without_a_session(setup):
    client, db, _, ids, _ = setup
    body = upload(client, ids["alex"], document_type="diagnosis_record", document_date="2026-08-30").json()
    assert body["session_id"] is None and body["document_date"] == "2026-08-30"
    assert db.query(TherapySession).count() == 0


def test_session_of_another_patient_is_rejected(setup):
    client, db, _, ids, _ = setup
    other = Patient(name="Sam")
    db.add(other)
    db.flush()
    foreign = TherapySession(patient_id=other.patient_id, therapist_id=ids["b"], session_date=date(2026, 9, 1))
    db.add(foreign)
    db.commit()
    response = upload(client, ids["alex"], session_id=foreign.session_id)
    assert response.status_code == 400
    assert db.query(Document).count() == 0


def test_future_record_date_is_rejected(setup):
    client, _, _, ids, _ = setup
    tomorrow = date.today() + timedelta(days=1)
    assert upload(client, ids["alex"], document_date=tomorrow.isoformat()).status_code == 400


# ---------- Deleting a patient ----------

def test_delete_keeps_audit_trail_and_logs_the_deletion(setup):
    client, db, who, ids, cleanup = setup
    client.get(f"/patients/{ids['alex']}")  # an audit row from before the deletion
    upload(client, ids["alex"], document_date="2026-09-05")
    db.add(TherapistNote(therapist_id=ids["a"], patient_id=ids["alex"], note_text="private"))
    db.commit()

    who["id"] = ids["admin"]
    assert client.delete(f"/patients/{ids['alex']}").status_code == 204

    actions = [row.action for row in db.scalars(select(AuditLog).where(AuditLog.patient_id == ids["alex"]))]
    assert "view_patient" in actions  # history from before the deletion survives
    assert "delete_patient_started" in actions and "delete_patient" in actions  # and the deletion is on record
    tombstone = db.get(Patient, ids["alex"])
    assert tombstone.name == f"Deleted patient #{ids['alex']}" and tombstone.date_of_birth is None
    assert tombstone.status == "Deleted"
    assert db.query(Document).count() == db.query(TherapySession).count() == db.query(TherapistNote).count() == 0
    assert cleanup == {"files": 1, "chunks": 1, "fail": False}


def test_deleted_patient_is_gone_for_everyone(setup):
    client, _, who, ids, _ = setup
    who["id"] = ids["admin"]
    client.delete(f"/patients/{ids['alex']}")
    assert client.delete(f"/patients/{ids['alex']}").status_code == 404  # already deleted
    who["id"] = ids["a"]
    assert client.get("/patients").json() == []
    assert client.get(f"/patients/{ids['alex']}").status_code == 403


def test_failed_cleanup_hides_the_patient_and_a_retry_finishes(setup):
    client, db, who, ids, cleanup = setup
    who["id"] = ids["admin"]
    cleanup["fail"] = True
    with pytest.raises(RuntimeError):
        client.delete(f"/patients/{ids['alex']}")
    assert db.get(Patient, ids["alex"]).status == "Deleting"
    who["id"] = ids["a"]
    assert client.get("/patients").json() == []  # hidden while half-deleted

    who["id"] = ids["admin"]
    cleanup["fail"] = False
    assert client.delete(f"/patients/{ids['alex']}").status_code == 204
    assert db.get(Patient, ids["alex"]).status == "Deleted"


def test_only_admins_can_delete(setup):
    client, _, _, ids, _ = setup
    assert client.delete(f"/patients/{ids['alex']}").status_code == 403


# ---------- Transfers ----------

def test_transfer_through_the_api_and_care_team_history(setup):
    client, db, who, ids, _ = setup
    assert client.post(f"/patients/{ids['alex']}/transfer", json={"email": "B@TEST.dev"}).json() == {"ok": True}
    assert client.get(f"/patients/{ids['alex']}").status_code == 403  # A lost access
    who["id"] = ids["b"]
    team = client.get(f"/patients/{ids['alex']}/care-team").json()
    assert [(t["name"], t["ended_at"] is None) for t in team] == [("Dr. A", False), ("Admin", True), ("Dr. B", True)]
    assert db.scalar(select(AuditLog).where(AuditLog.action == "transfer_patient")) is not None


def test_transfer_to_someone_who_already_has_access_adds_no_duplicate(setup):
    client, db, _, ids, _ = setup
    client.post(f"/patients/{ids['alex']}/transfer", json={"email": "admin@test.dev"})
    active = db.query(TherapistPatientAccess).filter_by(patient_id=ids["alex"], ended_at=None).all()
    assert [row.therapist_id for row in active] == [ids["admin"]]


# ---------- Notes ----------

def test_notes_edit_and_delete_through_the_api(setup):
    client, _, who, ids, _ = setup
    note = client.post(f"/patients/{ids['alex']}/notes", json={"note_text": "v1"}).json()
    assert client.put(f"/notes/{note['note_id']}", json={"note_text": "v2"}).json()["note_text"] == "v2"
    who["id"] = ids["admin"]  # has access to Alex, but it isn't their note
    assert client.put(f"/notes/{note['note_id']}", json={"note_text": "hacked"}).status_code == 404
    assert client.delete(f"/notes/{note['note_id']}").status_code == 404
    who["id"] = ids["a"]
    assert client.delete(f"/notes/{note['note_id']}").status_code == 204
    assert client.get(f"/patients/{ids['alex']}/notes").json() == []
