"""
The full ingestion pipeline for ONE uploaded document:

  Upload -> Extract Text -> Clean & Split -> Create Embeddings -> Store in Qdrant -> Update Status
"""

import logging

from sqlalchemy.orm import Session

from app import storage
from app.database import SessionLocal
from app.models import Document, TherapySession
from app.rag.chunking import split_into_chunks
from app.rag.embeddings import embed_texts
from app.rag.extract import extract_text
from app.rag.vector_store import store_chunks

logger = logging.getLogger(__name__)


def ingest_document(db: Session, document: Document) -> None:
    try:
        document.processing_status = "processing"
        db.commit()

        # 1. Load the original file and extract its text
        file_bytes = storage.load_file(document.storage_path)
        pages = extract_text(file_bytes, document.file_name)

        # The date we show in citations: the session date if linked, otherwise the upload date
        session = db.get(TherapySession, document.session_id) if document.session_id else None
        record_date = session.session_date if session else document.created_at.date()

        # 2. Clean and split into chunks, attaching labels (metadata) to each one
        chunk_texts: list[str] = []
        payloads: list[dict] = []
        for page_number, page_text in pages:
            for chunk in split_into_chunks(page_text):
                payloads.append({
                    "patient_id": document.patient_id,  # ⚠️ required for patient filtering
                    "session_id": document.session_id,
                    "document_id": document.document_id,
                    "therapist_id": document.uploaded_by,
                    "document_type": document.document_type,
                    "file_name": document.file_name,
                    "date": record_date.isoformat(),
                    "page_number": page_number,
                    "chunk_index": len(chunk_texts),
                    "text": chunk,
                })
                chunk_texts.append(chunk)

        if not chunk_texts:
            raise ValueError("No text found in document")

        # 3. Create embeddings and 4. store them in Qdrant
        vectors = embed_texts(chunk_texts)
        store_chunks(vectors, payloads)

        # 5. Update status
        document.processing_status = "processed"
    except Exception as error:
        document.processing_status = "failed"
        # Log IDs and the error TYPE only, never patient text.
        logger.error("Ingestion failed for document_id=%s (%s)", document.document_id, type(error).__name__)
    db.commit()


def ingest_document_in_background(document_id: int) -> None:
    """Used by the upload endpoint. Opens its own DB session because it runs after the request ends."""
    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        if document:
            ingest_document(db, document)
    finally:
        db.close()
