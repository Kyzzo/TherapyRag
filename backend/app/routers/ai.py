"""Ask + summaries. OWNER: Backend wires it; RAG/LLM roles own the services it calls."""

from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.routers import not_implemented

router = APIRouter(tags=["ai"])


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    filters: dict | None = None  # doc_types, date_from, date_to, session_id


@router.post("/patients/{patient_id}/ask")
def ask(patient_id: UUID, body: AskRequest):
    """Returns the answer object from llm.schemas.AnswerObject (DESIGN.md 9.2)."""
    not_implemented()


@router.post("/patients/{patient_id}/summary")
def generate_overview(patient_id: UUID):
    not_implemented()


@router.get("/patients/{patient_id}/summary")
def get_overview(patient_id: UUID):
    not_implemented()


@router.post("/sessions/{session_id}/summary")
def summarize_session(session_id: UUID):
    not_implemented()


@router.post("/summaries/{summary_id}/approve")
def approve_summary(summary_id: UUID):
    not_implemented()
