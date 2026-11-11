"""
The exact shape of data the API sends and receives (the "contract" with the frontend).
If you change something here, update frontend/src/api.ts too!

Owner: Backend / Database Engineer
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FromDatabase(BaseModel):
    """Lets these schemas be built straight from database rows."""

    model_config = ConfigDict(from_attributes=True)


# ---------- Therapists & patients ----------

class TherapistOut(FromDatabase):
    therapist_id: int
    name: str
    email: str
    role: str


class PatientOut(FromDatabase):
    patient_id: int
    name: str
    date_of_birth: date | None
    status: str

class PatientIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    date_of_birth: date | None = None
    status: str = Field(min_length=1, max_length=50)

class SessionOut(FromDatabase):
    session_id: int
    session_date: date
    session_type: str
    summary: str | None


class DiagnosisOut(FromDatabase):
    diagnosis_id: int
    diagnosis_code: str
    diagnosis_name: str
    diagnosis_date: date | None
    status: str


class DocumentOut(FromDatabase):
    document_id: int
    document_type: str
    file_name: str
    processing_status: str
    created_at: datetime


# ---------- Notes ----------

class NoteIn(BaseModel):
    note_text: str = Field(min_length=1, max_length=5000)


class NoteOut(FromDatabase):
    note_id: int
    note_text: str
    created_at: datetime
    updated_at: datetime


# ---------- Chat ----------

class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: int | None = None  # leave empty to start a new conversation
    # Optional: only search records inside this window (inclusive). Leave empty to search everything.
    date_from: date | None = None
    date_to: date | None = None
    last_sessions: int | None = Field(default=None, ge=1, le=100)  # "the past N sessions"

    @model_validator(mode="after")
    def dates_in_order(self) -> "ChatIn":
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must be on or before date_to")
        return self


class SourceOut(BaseModel):
    number: int  # matches [1], [2] in the answer text
    document_id: int
    session_id: int | None
    file_name: str
    date: str
    relevance_score: float
    preview: str  # first part of the chunk text


class ClaimOut(BaseModel):
    text: str
    sources: list[int]  # source numbers, matching SourceOut.number


class ChatOut(BaseModel):
    conversation_id: int
    status: str  # "answered", "partial", "insufficient_evidence" or "out_of_scope"
    answer: str  # ready-to-show text built from the claims, with [n] citations
    claims: list[ClaimOut] = []
    missing_info: str | None = None
    suggested_followups: list[str] = []
    sources: list[SourceOut]


class ConversationOut(FromDatabase):
    conversation_id: int
    title: str
    updated_at: datetime


class MessageOut(FromDatabase):
    message_id: int
    sender_type: str
    message_text: str
    created_at: datetime


class SectionOut(BaseModel):
    key: str  # e.g. "background", "recent_sessions"
    title: str  # e.g. "Background", "Recent sessions"
    claims: list[ClaimOut]  # empty = no evidence in the records for this section


class OverviewOut(BaseModel):
    """Used for both the patient overview and a single session's summary."""

    summary: str  # plain-text version of all sections, ready to show
    label: str
    sections: list[SectionOut] = []
    sources: list[SourceOut]
