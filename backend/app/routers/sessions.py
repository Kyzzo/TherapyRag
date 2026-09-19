"""Sessions CRUD. OWNER: Backend."""

from uuid import UUID

from fastapi import APIRouter

from app.routers import not_implemented

router = APIRouter(tags=["sessions"])


@router.get("/patients/{patient_id}/sessions")
def list_sessions(patient_id: UUID):
    not_implemented()


@router.post("/patients/{patient_id}/sessions")
def create_session(patient_id: UUID):
    not_implemented()


@router.get("/sessions/{session_id}")
def get_session(session_id: UUID):
    not_implemented()


@router.patch("/sessions/{session_id}")
def update_session(session_id: UUID):
    not_implemented()
