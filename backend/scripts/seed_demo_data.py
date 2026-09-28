"""
Fills the database with FICTIONAL demo data and ingests the demo transcripts.

Run from the backend/ folder (with docker compose running):
    python -m scripts.seed_demo_data

Creates:
  demo@therarag.dev  / demo1234  -> can see Alex Rivera and Jordan Lee
  other@therarag.dev / demo1234  -> can see Sam Patel only   (for testing patient isolation)

To start over:  docker compose down -v  then  docker compose up -d  and run this again.
"""

from datetime import date
from pathlib import Path

from sqlalchemy import select

from app import storage
from app.database import Base, SessionLocal, engine
from app.models import Diagnosis, Document, Patient, Therapist, TherapistPatientAccess, TherapySession
from app.rag.ingest import ingest_document
from app.rag.vector_store import ensure_collection
from app.security import hash_password

DEMO_FOLDER = Path(__file__).resolve().parents[2] / "data" / "demo"

# (patient name, file name, document type, session date)
DEMO_FILES = [
    ("Alex Rivera", "alex_diagnosis_record.txt", "diagnosis_record", date(2026, 8, 30)),
    ("Alex Rivera", "alex_session_2026-09-12.txt", "session_transcript", date(2026, 9, 12)),
    ("Alex Rivera", "alex_session_2026-09-19.txt", "session_transcript", date(2026, 9, 19)),
    ("Jordan Lee", "jordan_session_2026-09-15.txt", "session_transcript", date(2026, 9, 15)),
    ("Sam Patel", "sam_session_2026-09-10.txt", "session_transcript", date(2026, 9, 10)),
]


def main() -> None:
    Base.metadata.create_all(engine)
    storage.ensure_bucket()
    ensure_collection()
    db = SessionLocal()

    if db.scalar(select(Therapist).where(Therapist.email == "demo@therarag.dev")):
        print("Demo data already exists. Nothing to do.")
        return

    # --- Therapists ---
    demo = Therapist(name="Dr. Demo Therapist", email="demo@therarag.dev", password_hash=hash_password("demo1234"))
    other = Therapist(name="Dr. Other Therapist", email="other@therarag.dev", password_hash=hash_password("demo1234"))
    db.add_all([demo, other])
    db.flush()

    # --- Patients (all fictional) ---
    patients = {
        "Alex Rivera": Patient(name="Alex Rivera", date_of_birth=date(1994, 3, 14)),
        "Jordan Lee": Patient(name="Jordan Lee", date_of_birth=date(1988, 11, 2)),
        "Sam Patel": Patient(name="Sam Patel", date_of_birth=date(2000, 6, 21)),
    }
    db.add_all(patients.values())
    db.flush()

    # --- Who can see whom ---
    owner = {"Alex Rivera": demo, "Jordan Lee": demo, "Sam Patel": other}
    for name, patient in patients.items():
        db.add(TherapistPatientAccess(therapist_id=owner[name].therapist_id, patient_id=patient.patient_id))

    db.add(Diagnosis(
        patient_id=patients["Alex Rivera"].patient_id,
        diagnosis_code="F41.1",
        diagnosis_name="Generalized anxiety disorder",
        diagnosis_date=date(2026, 8, 30),
        diagnosed_by=demo.therapist_id,
    ))
    db.commit()

    # --- Sessions + documents, then run each through the ingestion pipeline ---
    for patient_name, file_name, document_type, session_date in DEMO_FILES:
        patient = patients[patient_name]
        therapist = owner[patient_name]

        session_id = None
        if document_type == "session_transcript":
            session = TherapySession(patient_id=patient.patient_id, therapist_id=therapist.therapist_id, session_date=session_date)
            db.add(session)
            db.flush()
            session_id = session.session_id

        storage_path = f"patients/{patient.patient_id}/demo_{file_name}"
        storage.save_file(storage_path, (DEMO_FOLDER / file_name).read_bytes())

        document = Document(
            patient_id=patient.patient_id,
            session_id=session_id,
            uploaded_by=therapist.therapist_id,
            document_type=document_type,
            file_name=file_name,
            storage_path=storage_path,
        )
        db.add(document)
        db.commit()

        ingest_document(db, document)
        print(f"  {file_name}: {document.processing_status}")

    db.close()
    print("Done! Log in with demo@therarag.dev / demo1234")


if __name__ == "__main__":
    main()
