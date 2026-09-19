"""Shared types for the RAG -> LLM hand-off contract (DESIGN.md 8.3).

Change only via PR with owner sign-off.
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from uuid import UUID


class DocType(StrEnum):
    SESSION_NOTE = "session_note"
    INTAKE_FORM = "intake_form"
    DIAGNOSIS_RECORD = "diagnosis_record"
    TREATMENT_PLAN = "treatment_plan"
    ASSESSMENT = "assessment"
    DISCHARGE_SUMMARY = "discharge_summary"
    PATIENT_CHECKIN = "patient_checkin"
    OTHER = "other"


@dataclass(frozen=True)
class RetrievedChunk:
    id: UUID
    document_id: UUID
    document_title: str
    session_id: UUID | None
    session_date: date | None
    section_label: str | None
    page_number: int | None
    doc_type: DocType
    content: str
    score: float


@dataclass(frozen=True)
class ParsedSection:
    """Output of parsing: text plus the structure chunking needs."""

    text: str
    heading: str | None = None
    page_number: int | None = None


@dataclass(frozen=True)
class Chunk:
    """Output of chunking, before embedding."""

    index: int
    content: str
    token_count: int
    section_label: str | None = None
    page_number: int | None = None
