"""
Loads the FICTIONAL demo records (data/demo/) straight into Qdrant, without Postgres or file storage.
Used by Phase 2 and the retrieval evaluation. The full app uses ingest.py instead.
"""

import csv
from pathlib import Path

from app.rag.chunking import build_chunks
from app.rag.embeddings import embed_texts
from app.rag.extract import extract_text
from app.rag.vector_store import ensure_collection, store_chunks

DEMO_FOLDER = Path(__file__).resolve().parents[3] / "data" / "demo"


def load_demo_documents() -> list[dict]:
    """The rows of data/demo/documents.csv: file, patient, document_type, date."""
    with open(DEMO_FOLDER / "documents.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def index_demo_documents() -> dict[str, int]:
    """Chunks, embeds, and stores every demo document. Returns {patient name: patient_id}."""
    documents = load_demo_documents()
    patient_ids: dict[str, int] = {}
    texts: list[str] = []
    payloads: list[dict] = []

    for document_id, row in enumerate(documents, start=1):
        patient_id = patient_ids.setdefault(row["patient"], len(patient_ids) + 1)
        pages = extract_text((DEMO_FOLDER / row["file"]).read_bytes(), row["file"])
        doc_texts, doc_payloads = build_chunks(pages, {
            "patient_id": patient_id,  # ⚠️ required for patient filtering
            "session_id": None,
            "document_id": document_id,
            "document_type": row["document_type"],
            "file_name": row["file"],
            "date": row["date"],
        })
        texts += doc_texts
        payloads += doc_payloads

    ensure_collection()
    store_chunks(embed_texts(texts), payloads)
    return patient_ids
