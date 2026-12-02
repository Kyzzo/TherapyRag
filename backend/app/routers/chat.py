"""
"Ask about this patient", the main RAG feature, plus chat history, the AI overview, and session summaries.
Read `ask_about_patient` top to bottom. It follows the RAG workflow step by step.

Every AI answer and summary is saved to the ai_outputs table with the prompt version and model that
produced it. Summaries are read back from there (GET), so they aren't regenerated on every page load.
"""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from openai import OpenAIError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_action
from app.database import get_db
from app.llm.answer import Answer, answer_question
from app.llm.citations import AIFormatError, Claim
from app.llm.prompts import AI_SUMMARY_LABEL
from app.llm.settings import load_llm_settings
from app.llm.summary import Summary, generate_patient_overview, generate_session_summary
from app.models import AIOutput, ChatConversation, ChatMessage, Document, MessageSource, Therapist, TherapySession
from app.rag.retrieve import find_relevant_chunks, get_overview_chunks, get_session_chunks
from app.schemas import (
    ChatIn,
    ChatOut,
    ClaimOut,
    ConversationOut,
    EvidenceOut,
    MessageOut,
    OverviewOut,
    SectionOut,
    SessionSummaryOut,
    SourceOut,
)
from app.rate_limit import limit_ai_requests, refund
from app.security import get_current_therapist, require_patient_access

router = APIRouter(tags=["AI Chat"])

AI_FORMAT_ERROR = "The AI returned an unreadable answer. Please try again."
AI_UNAVAILABLE = "The AI model isn't responding. Try again, or ask an admin to check the AI settings."


def chunks_to_sources(chunks: list[dict]) -> list[SourceOut]:
    """Numbered sources for the frontend. Number 1 = [1] in the answer text."""
    return [
        SourceOut(
            number=number,
            document_id=chunk["document_id"],
            session_id=chunk.get("session_id"),
            file_name=chunk["file_name"],
            date=chunk["date"],
            relevance_score=round(chunk["score"], 3),
            preview=chunk["text"][:200],
        )
        for number, chunk in enumerate(chunks, start=1)
    ]


def claim_to_out(claim: Claim) -> ClaimOut:
    return ClaimOut(
        text=claim.text,
        sources=claim.sources,
        evidence=[EvidenceOut(source=e.source, quote=e.quote) for e in claim.evidence],
    )


def save_output(
    db: Session,
    *,
    kind: str,
    result: Answer | Summary,
    sources: list[SourceOut],
    patient_id: int,
    therapist_id: int,
    session_id: int | None = None,
    message_id: int | None = None,
) -> AIOutput:
    row = AIOutput(
        kind=kind,
        patient_id=patient_id,
        session_id=session_id,
        message_id=message_id,
        therapist_id=therapist_id,
        status=getattr(result, "status", None),
        text=result.text,
        content=result.model_dump_json(),
        sources=json.dumps([s.model_dump() for s in sources]),
        prompt_version=result.prompt_version,
        model=result.model,
        removed_claims=result.removed_claims,
    )
    db.add(row)
    return row


HISTORY_TURNS = 3  # earlier question/answer pairs sent with a follow-up question


def is_stale(db: Session, row: AIOutput) -> bool:
    """
    True if the records changed after this summary was made: a document (of this session, for a session
    summary) was uploaded later, or a document it was built from has since been deleted.
    """
    query = select(Document.document_id, Document.created_at).where(Document.patient_id == row.patient_id)
    if row.session_id is not None:
        query = query.where(Document.session_id == row.session_id)
    current = db.execute(query).all()
    if any(created_at > row.created_at for _, created_at in current):
        return True
    used = {source["document_id"] for source in json.loads(row.sources)}
    return not used <= {document_id for document_id, _ in current}


def summary_from_row(row: AIOutput, db: Session) -> OverviewOut:
    """Turns a saved summary back into the API shape (the same shape POST returns)."""
    summary = Summary.model_validate_json(row.content)
    return OverviewOut(
        summary=summary.text,
        label=AI_SUMMARY_LABEL,
        sections=[
            SectionOut(key=section.key, title=section.title, claims=[claim_to_out(c) for c in section.claims])
            for section in summary.sections
        ],
        sources=[SourceOut(**s) for s in json.loads(row.sources)],
        generated_at=row.created_at,
        prompt_version=row.prompt_version,
        model=row.model,
        stale=is_stale(db, row),
    )


def latest_output(db: Session, kind: str, patient_id: int, session_id: int | None = None) -> AIOutput | None:
    query = select(AIOutput).where(AIOutput.kind == kind, AIOutput.patient_id == patient_id)
    if session_id is not None:
        query = query.where(AIOutput.session_id == session_id)
    return db.scalars(query.order_by(AIOutput.output_id.desc()).limit(1)).first()


def get_patient_session(db: Session, patient_id: int, session_id: int) -> TherapySession:
    session = db.get(TherapySession, session_id)
    if session is None or session.patient_id != patient_id:
        raise HTTPException(status_code=404, detail="Session not found.")
    return session


# ---------- Ask about this patient ----------

@router.post("/patients/{patient_id}/chat", response_model=ChatOut, dependencies=[Depends(limit_ai_requests)])
def ask_about_patient(
    patient_id: int,
    body: ChatIn,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    # Step 1: Is this therapist allowed to see this patient?
    require_patient_access(db, therapist.therapist_id, patient_id)
    log_action(db, therapist.therapist_id, patient_id, "ask_question", request)

    # Step 2: Continue an existing conversation, or start a new one
    if body.conversation_id:
        conversation = db.get(ChatConversation, body.conversation_id)
        if (
            conversation is None
            or conversation.therapist_id != therapist.therapist_id
            or conversation.patient_id != patient_id
        ):
            raise HTTPException(status_code=404, detail="Conversation not found.")
        history = recent_turns(db, conversation.conversation_id)
    else:
        history = []
        conversation = ChatConversation(patient_id=patient_id, therapist_id=therapist.therapist_id, title=body.question[:80])
        db.add(conversation)
        db.flush()  # gives the conversation its ID

    # Step 3: Find the most relevant chunks (THIS patient only, above the relevance floor,
    # and inside a date window if one was given)
    # A follow-up ("and last week?") is searched together with the previous question, so it finds the same topic.
    search_text = f"{history[-1][0]}\n{body.question}" if history else body.question
    chunks = find_relevant_chunks(
        search_text,
        patient_id,
        date_from=body.date_from,
        date_to=body.date_to,
        last_sessions=body.last_sessions,
    )

    # Step 4: Ask the AI to answer using only those chunks.
    # answer_question also removes any claim whose citations can't be verified against these chunks.
    try:
        answer = answer_question(body.question, chunks, load_llm_settings(db), history=history)
    except AIFormatError:
        raise HTTPException(status_code=502, detail=AI_FORMAT_ERROR)
    except (OpenAIError, ValueError):
        raise HTTPException(status_code=502, detail=AI_UNAVAILABLE)

    if answer.model is None:  # no records matched, so the AI wasn't called: doesn't count toward the hourly limit
        refund(therapist.therapist_id)

    # Step 5: Save the question, the answer, which sources were used, and the full AI output
    db.add(ChatMessage(conversation_id=conversation.conversation_id, sender_type="therapist", message_text=body.question))
    ai_message = ChatMessage(conversation_id=conversation.conversation_id, sender_type="ai", message_text=answer.text)
    db.add(ai_message)
    db.flush()
    for chunk in chunks:
        db.add(MessageSource(
            message_id=ai_message.message_id,
            document_id=chunk["document_id"],
            session_id=chunk.get("session_id"),
            chunk_id=chunk["chunk_id"],
            relevance_score=chunk["score"],
        ))
    sources = chunks_to_sources(chunks)
    save_output(
        db, kind="answer", result=answer, sources=sources,
        patient_id=patient_id, therapist_id=therapist.therapist_id, message_id=ai_message.message_id,
    )
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()

    # Step 6: Send the answer + sources back to the frontend
    return ChatOut(
        conversation_id=conversation.conversation_id,
        status=answer.status,
        answer=answer.text,
        claims=[claim_to_out(claim) for claim in answer.claims],
        missing_info=answer.missing_info,
        suggested_followups=answer.suggested_followups,
        sources=sources,
        prompt_version=answer.prompt_version,
    )


def recent_turns(db: Session, conversation_id: int) -> list[tuple[str, str]]:
    """The last few (question, answer) pairs of a conversation, oldest first."""
    messages = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.message_id.desc())
        .limit(HISTORY_TURNS * 2)
    ).all()[::-1]
    turns = []
    for question, answer in zip(messages, messages[1:]):
        if question.sender_type == "therapist" and answer.sender_type == "ai":
            turns.append((question.message_text, answer.message_text))
    return turns


# ---------- Patient overview ----------

@router.post("/patients/{patient_id}/overview", response_model=OverviewOut, dependencies=[Depends(limit_ai_requests)])
def generate_overview(
    patient_id: int,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    """Generates a NEW overview, saves it, and returns it."""
    require_patient_access(db, therapist.therapist_id, patient_id)
    log_action(db, therapist.therapist_id, patient_id, "generate_overview", request)
    chunks = get_overview_chunks(patient_id)  # a broad, date-ordered set, not one similarity search
    try:
        summary = generate_patient_overview(chunks, load_llm_settings(db))
    except AIFormatError:
        raise HTTPException(status_code=502, detail=AI_FORMAT_ERROR)
    except (OpenAIError, ValueError):
        raise HTTPException(status_code=502, detail=AI_UNAVAILABLE)
    row = save_output(
        db, kind="overview", result=summary, sources=chunks_to_sources(chunks),
        patient_id=patient_id, therapist_id=therapist.therapist_id,
    )
    db.commit()
    db.refresh(row)
    return summary_from_row(row, db)


@router.get("/patients/{patient_id}/overview", response_model=OverviewOut)
def get_overview(patient_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    """The most recently saved overview. 404 if none has been generated yet."""
    require_patient_access(db, therapist.therapist_id, patient_id)
    row = latest_output(db, "overview", patient_id)
    if row is None:
        raise HTTPException(status_code=404, detail="No overview generated yet.")
    return summary_from_row(row, db)


# ---------- Session summaries ----------

@router.post("/patients/{patient_id}/sessions/{session_id}/summary", response_model=OverviewOut, dependencies=[Depends(limit_ai_requests)])
def summarize_session(
    patient_id: int,
    session_id: int,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    """Generates a NEW summary of one session, saves it, and returns it."""
    require_patient_access(db, therapist.therapist_id, patient_id)
    get_patient_session(db, patient_id, session_id)
    log_action(db, therapist.therapist_id, patient_id, "generate_session_summary", request)

    chunks = get_session_chunks(patient_id, session_id)  # this session's documents only
    try:
        summary = generate_session_summary(chunks, load_llm_settings(db))
    except AIFormatError:
        raise HTTPException(status_code=502, detail=AI_FORMAT_ERROR)
    except (OpenAIError, ValueError):
        raise HTTPException(status_code=502, detail=AI_UNAVAILABLE)
    # Saved in ai_outputs, not sessions.summary: that column is the therapist's own summary.
    row = save_output(
        db, kind="session_summary", result=summary, sources=chunks_to_sources(chunks),
        patient_id=patient_id, therapist_id=therapist.therapist_id, session_id=session_id,
    )
    db.commit()
    db.refresh(row)
    return summary_from_row(row, db)


@router.get("/patients/{patient_id}/sessions/{session_id}/summary", response_model=OverviewOut)
def get_session_summary(
    patient_id: int, session_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)
):
    """The most recently saved summary of one session. 404 if none has been generated yet."""
    require_patient_access(db, therapist.therapist_id, patient_id)
    get_patient_session(db, patient_id, session_id)
    row = latest_output(db, "session_summary", patient_id, session_id)
    if row is None:
        raise HTTPException(status_code=404, detail="No summary generated for this session yet.")
    return summary_from_row(row, db)


@router.get("/patients/{patient_id}/session-summaries", response_model=list[SessionSummaryOut])
def list_session_summaries(
    patient_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)
):
    """The latest saved summary for every session that has one (for the session timeline)."""
    require_patient_access(db, therapist.therapist_id, patient_id)
    rows = db.scalars(
        select(AIOutput)
        .where(AIOutput.kind == "session_summary", AIOutput.patient_id == patient_id)
        .order_by(AIOutput.output_id.desc())
    ).all()
    latest: dict[int, AIOutput] = {}
    for row in rows:  # newest first, so the first row seen per session is its latest
        latest.setdefault(row.session_id, row)
    return [SessionSummaryOut(session_id=sid, summary=summary_from_row(row, db)) for sid, row in latest.items()]


# ---------- Chat history ----------

@router.get("/patients/{patient_id}/conversations", response_model=list[ConversationOut])
def list_conversations(patient_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    require_patient_access(db, therapist.therapist_id, patient_id)
    return db.scalars(
        select(ChatConversation)
        .where(ChatConversation.patient_id == patient_id, ChatConversation.therapist_id == therapist.therapist_id)
        .order_by(ChatConversation.updated_at.desc())
    ).all()


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def list_messages(conversation_id: int, db: Session = Depends(get_db), therapist: Therapist = Depends(get_current_therapist)):
    conversation = db.get(ChatConversation, conversation_id)
    if conversation is None or conversation.therapist_id != therapist.therapist_id:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    require_patient_access(db, therapist.therapist_id, conversation.patient_id)
    messages = db.scalars(
        select(ChatMessage).where(ChatMessage.conversation_id == conversation_id).order_by(ChatMessage.message_id)
    ).all()
    # Each AI answer's numbered sources were saved with it (ai_outputs), so reopened chats keep their citations.
    saved = db.scalars(
        select(AIOutput).where(AIOutput.kind == "answer", AIOutput.message_id.in_([m.message_id for m in messages]))
    ).all()
    saved_by_message = {row.message_id: row for row in saved}

    def details(message: ChatMessage) -> dict:
        row = saved_by_message.get(message.message_id)
        if row is None:
            return {}
        answer = Answer.model_validate_json(row.content)
        return dict(
            sources=[SourceOut(**s) for s in json.loads(row.sources)],
            status=answer.status,
            claims=[claim_to_out(claim) for claim in answer.claims],
            missing_info=answer.missing_info,
            suggested_followups=answer.suggested_followups,
        )

    return [
        MessageOut(
            message_id=m.message_id,
            sender_type=m.sender_type,
            message_text=m.message_text,
            created_at=m.created_at,
            **details(m),
        )
        for m in messages
    ]
