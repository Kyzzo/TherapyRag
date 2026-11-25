"""Upload documents, list them, and download the originals."""

import uuid
from datetime import date
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config, storage
from app.audit import log_action
from app.database import get_db
from app.models import Document, Therapist, TherapySession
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
    document_date: date | None = Form(None),  # when the record was WRITTEN (e.g. the session date), not uploaded
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    require_patient_access(db, therapist.therapist_id, patient_id, write=True)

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

    if document_date is not None and document_date > date.today():
        raise HTTPException(status_code=400, detail="The record date can't be in the future.")

    # Link to a session: an explicit one must belong to THIS patient; a transcript without one gets a
    # new session on its record date, so it appears on the timeline and can be summarized.
    if session_id is not None:
        session = db.get(TherapySession, session_id)
        if session is None or session.patient_id != patient_id:
            raise HTTPException(status_code=400, detail="That session doesn't belong to this patient.")
    elif document_type == "session_transcript":
        session = TherapySession(
            patient_id=patient_id,
            therapist_id=therapist.therapist_id,
            session_date=document_date or date.today(),
        )
        db.add(session)
        db.flush()  # gives the session its ID
        session_id = session.session_id

    # 2. Save the original file. A random name stops people guessing file paths.
    storage_path = f"patients/{patient_id}/{uuid.uuid4()}{extension}"
    storage.save_file(storage_path, data)

    # 3. Record it in the database
    document = Document(
        patient_id=patient_id,
        session_id=session_id,
        uploaded_by=therapist.therapist_id,
        document_type=document_type,
        document_date=document_date,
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
