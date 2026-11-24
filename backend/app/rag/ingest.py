"""
The full ingestion pipeline for ONE uploaded document:

  Upload -> Extract Text -> Clean & Split -> Create Embeddings -> Store in Qdrant -> Update Status
"""

import logging

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import storage
from app.database import SessionLocal
from app.models import Document, TherapySession, Patient
from app.rag.chunking import build_chunks
from app.rag.embeddings import embed_texts
from app.rag.extract import extract_text
from app.rag.vector_store import store_chunks

logger = logging.getLogger(__name__)


def ingest_document(db: Session, document: Document) -> None:
    document_id = document.document_id
    patient_id = document.patient_id

    try:
        document.processing_status = "processing"
        db.commit()

        # 1. Load the original file and extract its text
        file_bytes = storage.load_file(document.storage_path)
        pages = extract_text(file_bytes, document.file_name)

        # The date we show in citations: the session date, else the document's own date, else the upload date
        session = db.get(TherapySession, document.session_id) if document.session_id else None
        record_date = session.session_date if session else document.document_date or document.created_at.date()

        # 2. Clean and split into chunks, attaching labels (metadata) to each one
        chunk_texts, payloads = build_chunks(pages, {
            "patient_id": document.patient_id,  # ⚠️ required for patient filtering
            "session_id": document.session_id,
            "document_id": document.document_id,
            "therapist_id": document.uploaded_by,
            "document_type": document.document_type,
            "file_name": document.file_name,
            "date": record_date.isoformat(),
        })

        if not chunk_texts:
            raise ValueError("No text found in document")

        # 3. Create embeddings
        vectors = embed_texts(chunk_texts)

        patient_status = db.scalar(
            select(Patient.status)
            .where(Patient.patient_id == patient_id)
            .with_for_update()
        )

        if patient_status is None or patient_status == "Deleting":
            db.rollback()
            return

        # 4. store them in Qdrant
        store_chunks(vectors, payloads)

        # 5. Update status
        document.processing_status = "processed"
        db.commit()

    except Exception as error:
        db.rollback()

        db.execute(
            update(Document)
            .where(Document.document_id == document_id)
            .values(processing_status = "failed")
        )
        db.commit()
        # Log IDs and the error TYPE only, never patient text.
        logger.error("Ingestion failed for document_id=%s (%s)", document.document_id, type(error).__name__)


def ingest_document_in_background(document_id: int) -> None:
    """Used by the upload endpoint. Opens its own DB session because it runs after the request ends."""
    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        if document:
            ingest_document(db, document)
    finally:
        db.close()
