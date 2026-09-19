"""Document upload + metadata. OWNER: Backend (Ryann). Ingestion runs async in app/worker.py."""

from uuid import UUID

from fastapi import APIRouter

from app.routers import not_implemented

router = APIRouter(tags=["documents"])


@router.post("/patients/{patient_id}/documents")
def upload_document(patient_id: UUID):
    """multipart upload; validate type/size, sha256 dedupe, store file, enqueue ingestion job."""
    not_implemented()


@router.get("/patients/{patient_id}/documents")
def list_documents(patient_id: UUID):
    not_implemented()


@router.get("/documents/{document_id}")
def get_document(document_id: UUID):
    not_implemented()


@router.get("/documents/{document_id}/file")
def download_document(document_id: UUID):
    not_implemented()


@router.get("/documents/{document_id}/status")
def document_status(document_id: UUID):
    not_implemented()


@router.delete("/documents/{document_id}")
def delete_document(document_id: UUID):
    not_implemented()
