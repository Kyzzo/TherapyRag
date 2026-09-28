"""Upload documents, list them, and download the originals."""

import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config, storage
from app.audit import log_action
from app.database import get_db
from app.models import Document, Therapist
from app.rag.ingest import ingest_document_in_background
from app.schemas import DocumentOut
from app.security import get_current_therapist, require_patient_access

router = APIRouter(tags=["Documents"])

CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}


@router.post("/patients/{patient_id}/documents", response_model=DocumentOut)
async def upload_document(
    patient_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    document_type: str = Form("session_transcript"),
    session_id: int | None = Form(None),
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    require_patient_access(db, therapist.therapist_id, patient_id)

    # 1. Validate the file
    file_name = Path(file.filename or "upload").name
    extension = Path(file_name).suffix.lower()
    if extension not in config.ALLOWED_FILE_TYPES:
        raise HTTPException(status_code=400, detail="Only PDF, DOCX, and TXT files are allowed.")
    data = await file.read()
    if len(data) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File is too large (10 MB max).")
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="File is empty.")

    # 2. Save the original file. A random name stops people guessing file paths.
    storage_path = f"patients/{patient_id}/{uuid.uuid4()}{extension}"
    storage.save_file(storage_path, data)

    # 3. Record it in the database
    document = Document(
        patient_id=patient_id,
        session_id=session_id,
        uploaded_by=therapist.therapist_id,
        document_type=document_type,
        file_name=file_name,
        storage_path=storage_path,
        processing_status="pending",
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    log_action(db, therapist.therapist_id, patient_id, "upload_document", request)

    # 4. Process it (extract, chunk, embed, store) after we reply, so the upload feels fast
    background_tasks.add_task(ingest_document_in_background, document.document_id)
    return document


@router.get("/patients/{patient_id}/documents", response_model=list[DocumentOut])
def list_documents(patient_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    require_patient_access(db, therapist.therapist_id, patient_id)
    return db.scalars(
        select(Document).where(Document.patient_id == patient_id).order_by(Document.created_at.desc())
    ).all()


@router.get("/documents/{document_id}/file")
def download_document(
    document_id: int,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    require_patient_access(db, therapist.therapist_id, document.patient_id)
    log_action(db, therapist.therapist_id, document.patient_id, "view_document", request)

    extension = Path(document.file_name).suffix.lower()
    return Response(
        content=storage.load_file(document.storage_path),
        media_type=CONTENT_TYPES.get(extension, "application/octet-stream"),
        headers={"Content-Disposition": f'inline; filename="{document.file_name}"'},
    )
