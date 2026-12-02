"""
Database tables. Each class = one table. Each attribute = one column.

Owner: Backend / Database Engineer
Tip: `Mapped[str | None]` means the column is optional (can be empty).
"""

from datetime import date, datetime

from sqlalchemy import Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Therapist(Base):
    __tablename__ = "therapists"

    therapist_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    clerk_user_id: Mapped[str | None] = mapped_column(String(100), unique=True)  # links to the Clerk account; set on first sign-in
    role: Mapped[str] = mapped_column(String(50), default="therapist")  # "therapist" or "admin"
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Set by an admin when someone leaves the practice: they can't sign in to the API any more. Empty = active.
    deactivated_at: Mapped[datetime | None]


class Patient(Base):
    __tablename__ = "patients"

    patient_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    date_of_birth: Mapped[date | None]
    contact_information: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(50), default="active")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class TherapistPatientAccess(Base):
    """Controls WHICH therapist can see WHICH patient. The heart of our security."""

    __tablename__ = "therapist_patient_access"

    access_id: Mapped[int] = mapped_column(primary_key=True)
    therapist_id: Mapped[int] = mapped_column(ForeignKey("therapists.therapist_id"))
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    access_level: Mapped[str] = mapped_column(String(50), default="full")  # e.g. "full", "read_only"
    assigned_at: Mapped[datetime] = mapped_column(server_default=func.now())
    ended_at: Mapped[datetime | None]  # empty = access is still active


class TherapySession(Base):
    """One therapy session. (Named TherapySession so it doesn't clash with a database "session".)"""

    __tablename__ = "sessions"

    session_id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    therapist_id: Mapped[int] = mapped_column(ForeignKey("therapists.therapist_id"))
    session_date: Mapped[date]
    session_type: Mapped[str] = mapped_column(String(50), default="individual")
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Document(Base):
    """An uploaded file. The file itself lives in object storage; this row points to it."""

    __tablename__ = "documents"

    document_id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    session_id: Mapped[int | None] = mapped_column(ForeignKey("sessions.session_id"))  # optional link
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("therapists.therapist_id"))
    document_type: Mapped[str] = mapped_column(String(50))  # "session_transcript", "diagnosis_record", "clinical_note"
    file_name: Mapped[str] = mapped_column(String(300))
    storage_path: Mapped[str] = mapped_column(String(500))
    document_date: Mapped[date | None]  # date the record was written (e.g. a diagnosis date), if known
    processing_status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/processing/processed/failed
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Diagnosis(Base):
    __tablename__ = "diagnoses"

    diagnosis_id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    diagnosis_code: Mapped[str] = mapped_column(String(20))  # e.g. ICD-10 "F41.1"
    diagnosis_name: Mapped[str] = mapped_column(String(200))
    diagnosis_date: Mapped[date | None]
    diagnosed_by: Mapped[int | None] = mapped_column(ForeignKey("therapists.therapist_id"))
    status: Mapped[str] = mapped_column(String(50), default="active")


class ChatConversation(Base):
    __tablename__ = "chat_conversations"

    conversation_id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    therapist_id: Mapped[int] = mapped_column(ForeignKey("therapists.therapist_id"))
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    message_id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("chat_conversations.conversation_id"))
    sender_type: Mapped[str] = mapped_column(String(20))  # "therapist" or "ai"
    message_text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class MessageSource(Base):
    """Which chunks the AI used for an answer, so we can show citations later."""

    __tablename__ = "message_sources"

    source_id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("chat_messages.message_id"))
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.document_id"))
    session_id: Mapped[int | None] = mapped_column(ForeignKey("sessions.session_id"))
    chunk_id: Mapped[str] = mapped_column(String(100))  # the point ID in Qdrant
    relevance_score: Mapped[float] = mapped_column(Float)


class TherapistNote(Base):
    """PRIVATE notes: only the therapist who wrote them can see them."""

    __tablename__ = "therapist_notes"

    note_id: Mapped[int] = mapped_column(primary_key=True)
    therapist_id: Mapped[int] = mapped_column(ForeignKey("therapists.therapist_id"))
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"))
    note_text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class AuditLog(Base):
    """Who did what to which patient, and when. Never store patient text here."""

    __tablename__ = "audit_logs"

    log_id: Mapped[int] = mapped_column(primary_key=True)
    therapist_id: Mapped[int] = mapped_column(ForeignKey("therapists.therapist_id"))
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patients.patient_id"))
    action: Mapped[str] = mapped_column(String(100))  # e.g. "view_patient", "ask_question"
    timestamp: Mapped[datetime] = mapped_column(server_default=func.now())
    ip_address: Mapped[str | None] = mapped_column(String(50))


class AIOutput(Base):
    """
    Every AI-generated answer and summary, with the prompt version and model that produced it.

    A new table (instead of new columns on sessions / chat_messages) because the app creates tables
    with create_all, which adds missing tables but never changes existing ones: no migration needed.
    Owner: LLM (Talan). Summaries are kept as history; the newest row of a kind is the current one.
    """

    __tablename__ = "ai_outputs"

    output_id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))  # "answer", "overview" or "session_summary"
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.patient_id"), index=True)
    session_id: Mapped[int | None] = mapped_column(ForeignKey("sessions.session_id"))  # session summaries
    message_id: Mapped[int | None] = mapped_column(ForeignKey("chat_messages.message_id"))  # answers
    therapist_id: Mapped[int] = mapped_column(ForeignKey("therapists.therapist_id"))  # who generated it
    status: Mapped[str | None] = mapped_column(String(30))  # answers only, e.g. "answered"
    text: Mapped[str] = mapped_column(Text)  # what the therapist saw, with [n] citations
    content: Mapped[str] = mapped_column(Text)  # full structured result as JSON (claims, quotes, sections)
    sources: Mapped[str] = mapped_column(Text)  # JSON list of the numbered sources [1], [2], ... as shown
    prompt_version: Mapped[str] = mapped_column(String(50))  # e.g. "qa-1a2b3c4d" (see app/llm/prompts.py)
    model: Mapped[str | None] = mapped_column(String(50))  # None = no AI call was made
    removed_claims: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Invitation(Base):
    """
    Who is allowed to create an account. Sign-up is closed: a new Clerk account only gets a therapist
    row if an admin invited its (verified) email first. Owner: Admin feature.
    """

    __tablename__ = "invitations"

    invitation_id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), index=True)  # stored lowercase
    role: Mapped[str] = mapped_column(String(50), default="therapist")  # role given on sign-up
    invited_by: Mapped[int] = mapped_column(ForeignKey("therapists.therapist_id"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    accepted_at: Mapped[datetime | None]  # set when the invited person signs up
    revoked_at: Mapped[datetime | None]  # set when an admin cancels it


class AISetting(Base):
    """
    Which AI model the practice uses, set by an admin. One row (id 1); no row = use .env.
    The API key is stored ENCRYPTED (see app/llm/settings.py) and is never sent back to the browser.
    """

    __tablename__ = "ai_settings"

    setting_id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(30), default="litellm")  # "litellm" or "openai_compatible" (see app/llm/settings.py)
    base_url: Mapped[str | None] = mapped_column(String(300))  # server address, e.g. http://localhost:1234/v1 (LM Studio)
    answer_model: Mapped[str] = mapped_column(String(100))
    summary_model: Mapped[str] = mapped_column(String(100))
    judge_model: Mapped[str | None] = mapped_column(String(100))  # empty = same as answer_model
    api_key_encrypted: Mapped[str | None] = mapped_column(Text)  # empty = use OPENAI_API_KEY from .env
    judge_live: Mapped[bool] = mapped_column(default=False)  # also check live answers with the judge
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("therapists.therapist_id"))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
