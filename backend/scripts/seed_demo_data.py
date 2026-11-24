"""
Fills the database with FICTIONAL demo data and ingests the demo transcripts.

Run from the backend/ folder (with docker compose running):
    python -m scripts.seed_demo_data

Creates two therapists (they sign in through Clerk, see docs/SETUP.md):
  demo@therarag.dev   -> can see Alex Rivera and Jordan Lee
  other@therarag.dev  -> can see Sam Patel only   (for testing patient isolation)
The first Clerk sign-in with each email links that Clerk account to its therapist row.

The list of demo files is data/demo/documents.csv.
To start over:  docker compose down -v  then  docker compose up -d  and run this again.
"""

from datetime import date

from sqlalchemy import select

from app import storage
from app.database import SessionLocal
from app.migrations import run_migrations
from app.models import Diagnosis, Document, Patient, Therapist, TherapistPatientAccess, TherapySession
from app.rag.demo_index import DEMO_FOLDER, load_demo_documents
from app.rag.ingest import ingest_document
from app.rag.vector_store import ensure_collection


def main() -> None:
    run_migrations()  # create / update the tables
    storage.ensure_bucket()
    ensure_collection()
    db = SessionLocal()

    if db.scalar(select(Therapist).where(Therapist.email == "demo@therarag.dev")):
        print("Demo data already exists. Nothing to do.")
        return

    # --- Therapists ---
    demo = Therapist(name="Dr. Demo Therapist", email="demo@therarag.dev")
    other = Therapist(name="Dr. Other Therapist", email="other@therarag.dev")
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
    for row in load_demo_documents():
        file_name, document_type = row["file"], row["document_type"]
        record_date = date.fromisoformat(row["date"])
        patient = patients[row["patient"]]
        therapist = owner[row["patient"]]

        session_id = None
        if document_type == "session_transcript":
            session = TherapySession(patient_id=patient.patient_id, therapist_id=therapist.therapist_id, session_date=record_date)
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
            document_date=record_date,
        )
        db.add(document)
        db.commit()

        ingest_document(db, document)
        print(f"  {file_name}: {document.processing_status}")

    db.close()
    print("Done! Sign in as demo@therarag.dev (see docs/SETUP.md)")


if __name__ == "__main__":
    main()
