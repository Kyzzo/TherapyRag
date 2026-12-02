"""
The exact shape of data the API sends and receives (the "contract" with the frontend).
If you change something here, update frontend/src/api.ts too!

Owner: Backend / Database Engineer
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class FromDatabase(BaseModel):
    """Lets these schemas be built straight from database rows."""

    model_config = ConfigDict(from_attributes=True)


# Allowed values. The frontend's dropdowns use exactly these.
PATIENT_STATUSES = ("active", "inactive")  # "Deleting"/"Deleted" are set only by the delete endpoint
DOCUMENT_TYPES = ("session_transcript", "diagnosis_record", "clinical_note")
DIAGNOSIS_STATUSES = ("active", "resolved", "ruled_out")
SESSION_TYPES = ("individual", "couples", "family", "group", "intake", "phone")
ACCESS_LEVELS = ("full", "read_only")


def _blank_to_none(value):
    """Browsers send "" for an empty date field; treat it as "not given"."""
    return None if isinstance(value, str) and not value.strip() else value


def _one_of(value: str, allowed: tuple[str, ...], what: str) -> str:
    cleaned = value.strip().lower()
    if cleaned not in allowed:
        raise ValueError(f"{what} must be one of: {', '.join(allowed)}")
    return cleaned


def _not_in_future(value: date | None) -> date | None:
    if value is not None and value > date.today():
        raise ValueError("The date can't be in the future")
    return value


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
    access_level: str | None = None  # the signed-in therapist's access ("full" / "read_only"); profile only

class PatientIn(BaseModel):
    """Used to add a patient and to edit one."""

    name: str = Field(min_length=1, max_length=200)
    date_of_birth: date | None = None
    status: str = "active"

    @field_validator("date_of_birth", mode="before")
    @classmethod
    def blank_dob(cls, value):
        return _blank_to_none(value)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter the patient's name")
        return value.strip()

    @field_validator("status")
    @classmethod
    def known_status(cls, value: str) -> str:
        return _one_of(value, PATIENT_STATUSES, "Status")

    @field_validator("date_of_birth")
    @classmethod
    def birth_not_in_future(cls, value: date | None) -> date | None:
        return _not_in_future(value)


class SessionOut(FromDatabase):
    session_id: int
    session_date: date
    session_type: str
    summary: str | None  # the therapist's own summary (AI summaries are separate)


class SessionIn(BaseModel):
    """Add a session by hand (without uploading a transcript), or edit one."""

    session_date: date
    session_type: str = "individual"
    summary: str | None = Field(default=None, max_length=5000)

    @field_validator("session_type")
    @classmethod
    def known_type(cls, value: str) -> str:
        return _one_of(value, SESSION_TYPES, "Session type")

    @field_validator("session_date")
    @classmethod
    def session_not_in_future(cls, value: date) -> date:
        return _not_in_future(value)

    @field_validator("summary")
    @classmethod
    def blank_summary(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class DiagnosisOut(FromDatabase):
    diagnosis_id: int
    diagnosis_code: str
    diagnosis_name: str
    diagnosis_date: date | None
    status: str


class DiagnosisIn(BaseModel):
    diagnosis_code: str = Field(min_length=1, max_length=20)  # e.g. ICD-10 "F41.1"
    diagnosis_name: str = Field(min_length=1, max_length=200)
    diagnosis_date: date | None = None
    status: str = "active"

    @field_validator("diagnosis_date", mode="before")
    @classmethod
    def blank_date(cls, value):
        return _blank_to_none(value)

    @field_validator("diagnosis_code", "diagnosis_name")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("This field can't be blank")
        return value.strip()

    @field_validator("status")
    @classmethod
    def known_status(cls, value: str) -> str:
        return _one_of(value, DIAGNOSIS_STATUSES, "Status")

    @field_validator("diagnosis_date")
    @classmethod
    def date_not_in_future(cls, value: date | None) -> date | None:
        return _not_in_future(value)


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
    # AI answers only (same meaning as in ChatOut), so a reopened chat shows what a fresh answer shows
    status: str | None = None
    claims: list[ClaimOut] = []
    missing_info: str | None = None
    suggested_followups: list[str] = []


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
    # True = records were added or removed after this was generated, so it may be out of date
    stale: bool = False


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
    active: bool = True  # False = deactivated by an admin
    patient_count: int = 0  # patients currently assigned


class TherapistUpdateIn(BaseModel):
    """Leave a field out to keep it."""

    role: str | None = None  # "therapist" or "admin"
    active: bool | None = None  # False = deactivate (can't sign in), True = reactivate


class AccessOut(BaseModel):
    """One therapist's current access to a patient."""

    access_id: int
    therapist_id: int
    name: str
    email: str
    access_level: str
    assigned_at: datetime
    therapist_active: bool = True  # False = this therapist was deactivated: reassign the patient


class AdminPatientOut(BaseModel):
    patient_id: int
    name: str
    date_of_birth: date | None
    status: str
    care_team: list[AccessOut]  # empty = nobody can open this patient


class AccessIn(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    access_level: str = "full"

    @field_validator("access_level")
    @classmethod
    def known_level(cls, value: str) -> str:
        return _one_of(value, ACCESS_LEVELS, "Access level")


class AuditLogOut(BaseModel):
    log_id: int
    timestamp: datetime
    action: str
    therapist_id: int
    therapist_name: str
    patient_id: int | None
    patient_name: str | None  # "Deleted patient #n" after a deletion
    ip_address: str | None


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
    access_level: str = "full"  # "full" or "read_only"
