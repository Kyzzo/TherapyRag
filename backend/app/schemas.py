"""
The exact shape of data the API sends and receives (the "contract" with the frontend).
If you change something here, update frontend/src/api.ts too!

Owner: Backend / Database Engineer
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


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


class SourceOut(BaseModel):
    number: int  # matches [1], [2] in the answer text
    document_id: int
    session_id: int | None
    file_name: str
    date: str
    relevance_score: float
    preview: str  # first part of the chunk text


class ChatOut(BaseModel):
    conversation_id: int
    answer: str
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


class OverviewOut(BaseModel):
    summary: str
    label: str
    sources: list[SourceOut]
