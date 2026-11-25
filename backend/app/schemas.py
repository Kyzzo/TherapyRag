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
    created_at: datetime  # when it was uploaded
    document_date: date | None = None  # when the record was written (set on upload)
    session_id: int | None = None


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


class EvidenceOut(BaseModel):
    source: int  # matches SourceOut.number
    quote: str  # exact words from that source, checked by code (good for "show me where it says this")


class ClaimOut(BaseModel):
    text: str
    sources: list[int]  # source numbers, matching SourceOut.number
    evidence: list[EvidenceOut] = []


class ChatOut(BaseModel):
    conversation_id: int
    status: str  # "answered", "partial", "insufficient_evidence" or "out_of_scope"
    answer: str  # ready-to-show text built from the claims, with [n] citations
    claims: list[ClaimOut] = []
    missing_info: str | None = None
    suggested_followups: list[str] = []
    sources: list[SourceOut]
    prompt_version: str | None = None  # which prompt produced this (see app/llm/prompts.py)


class ConversationOut(FromDatabase):
    conversation_id: int
    title: str
    updated_at: datetime


class MessageOut(FromDatabase):
    message_id: int
    sender_type: str
    message_text: str
    created_at: datetime
    sources: list["SourceOut"] = []  # AI answers: the numbered sources their [n] citations point to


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
    # Where it came from: saved summaries are returned as-is until someone regenerates them.
    generated_at: datetime | None = None
    prompt_version: str | None = None
    model: str | None = None


class SessionSummaryOut(BaseModel):
    """The latest saved AI summary of one session (for the timeline)."""

    session_id: int
    summary: OverviewOut


# ---------- Admin ----------

class InvitationIn(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    role: str = "therapist"  # "therapist" or "admin"


class InvitationOut(FromDatabase):
    invitation_id: int
    email: str
    role: str
    created_at: datetime
    accepted_at: datetime | None
    revoked_at: datetime | None


class TherapistAdminOut(BaseModel):
    therapist_id: int
    name: str
    email: str
    role: str
    signed_in: bool  # False = account exists (e.g. seeded) but nobody has signed in to it yet


class AISettingsIn(BaseModel):
    provider: str = "openai"  # "openai" or "openai_compatible"
    base_url: str | None = Field(default=None, max_length=300)  # e.g. http://localhost:11434/v1 (Ollama)
    answer_model: str = Field(min_length=1, max_length=100)
    summary_model: str = Field(min_length=1, max_length=100)
    judge_model: str | None = Field(default=None, max_length=100)  # empty = same as answer_model
    api_key: str | None = Field(default=None, max_length=500)  # empty = keep the saved key
    clear_api_key: bool = False
    judge_live: bool = False


class AISettingsOut(BaseModel):
    source: str  # "saved" (set in the app) or "env" (nothing saved yet: .env defaults)
    provider: str
    base_url: str | None
    answer_model: str
    summary_model: str
    judge_model: str
    judge_live: bool
    api_key_hint: str | None  # e.g. "…abcd" or "from .env"; the key itself is never returned
    updated_at: datetime | None = None


class AITestOut(BaseModel):
    ok: bool
    model: str
    message: str


class CareTeamEntryOut(BaseModel):
    """One therapist's assignment to a patient. ended_at empty = still assigned."""

    name: str
    assigned_at: datetime
    ended_at: datetime | None
