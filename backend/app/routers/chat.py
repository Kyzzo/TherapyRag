"""
"Ask about this patient", the main RAG feature, plus chat history and the AI overview.
Read `ask_about_patient` top to bottom. It follows the RAG workflow step by step.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audit import log_action
from app.database import get_db
from app.llm.answer import answer_question
from app.llm.citations import AIFormatError
from app.llm.prompts import AI_SUMMARY_LABEL
from app.llm.summary import Summary, generate_patient_overview, generate_session_summary
from app.models import ChatConversation, ChatMessage, MessageSource, Therapist, TherapySession
from app.rag.retrieve import find_relevant_chunks, get_overview_chunks, get_session_chunks
from app.schemas import (
    ChatIn,
    ChatOut,
    ClaimOut,
    ConversationOut,
    MessageOut,
    OverviewOut,
    SectionOut,
    SourceOut,
)

AI_FORMAT_ERROR = "The AI returned an unreadable answer. Please try again."
from app.security import get_current_therapist, require_patient_access

router = APIRouter(tags=["AI Chat"])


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


@router.post("/patients/{patient_id}/chat", response_model=ChatOut)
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
    else:
        conversation = ChatConversation(patient_id=patient_id, therapist_id=therapist.therapist_id, title=body.question[:80])
        db.add(conversation)
        db.flush()  # gives the conversation its ID

    # Step 3: Find the most relevant chunks (filtered to THIS patient only, and to a date window if one was given)
    chunks = find_relevant_chunks(
        body.question,
        patient_id,
        date_from=body.date_from,
        date_to=body.date_to,
        last_sessions=body.last_sessions,
    )

    # Step 4: Ask the AI to answer using only those chunks.
    # answer_question also removes any claim that doesn't cite one of these chunks.
    try:
        answer = answer_question(body.question, chunks)
    except AIFormatError:
        raise HTTPException(status_code=502, detail=AI_FORMAT_ERROR)

    # Step 5: Save the question, the answer, and which sources were used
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
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()

    # Step 6: Send the answer + sources back to the frontend
    return ChatOut(
        conversation_id=conversation.conversation_id,
        status=answer.status,
        answer=answer.text,
        claims=[ClaimOut(text=claim.text, sources=claim.sources) for claim in answer.claims],
        missing_info=answer.missing_info,
        suggested_followups=answer.suggested_followups,
        sources=chunks_to_sources(chunks),
    )


@router.post("/patients/{patient_id}/overview", response_model=OverviewOut)
def generate_overview(
    patient_id: int,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    require_patient_access(db, therapist.therapist_id, patient_id)
    log_action(db, therapist.therapist_id, patient_id, "generate_overview", request)
    chunks = get_overview_chunks(patient_id)  # a broad, date-ordered set, not one similarity search
    try:
        summary = generate_patient_overview(chunks)
    except AIFormatError:
        raise HTTPException(status_code=502, detail=AI_FORMAT_ERROR)
    return summary_to_out(summary, chunks)


@router.post("/patients/{patient_id}/sessions/{session_id}/summary", response_model=OverviewOut)
def summarize_session(
    patient_id: int,
    session_id: int,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    require_patient_access(db, therapist.therapist_id, patient_id)
    session = db.get(TherapySession, session_id)
    if session is None or session.patient_id != patient_id:
        raise HTTPException(status_code=404, detail="Session not found.")
    log_action(db, therapist.therapist_id, patient_id, "generate_session_summary", request)

    chunks = get_session_chunks(patient_id, session_id)  # this session's documents only
    try:
        summary = generate_session_summary(chunks)
    except AIFormatError:
        raise HTTPException(status_code=502, detail=AI_FORMAT_ERROR)
    # Not saved to sessions.summary on purpose: that column could hold the therapist's own summary.
    return summary_to_out(summary, chunks)


def summary_to_out(summary: Summary, chunks: list[dict]) -> OverviewOut:
    return OverviewOut(
        summary=summary.text,
        label=AI_SUMMARY_LABEL,
        sections=[
            SectionOut(
                key=section.key,
                title=section.title,
                claims=[ClaimOut(text=claim.text, sources=claim.sources) for claim in section.claims],
            )
            for section in summary.sections
        ],
        sources=chunks_to_sources(chunks),
    )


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
    # TODO (Backend, Week 5): also return each AI message's sources from message_sources.
    return db.scalars(
        select(ChatMessage).where(ChatMessage.conversation_id == conversation_id).order_by(ChatMessage.message_id)
    ).all()
