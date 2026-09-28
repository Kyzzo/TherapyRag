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
from app.llm.prompts import AI_SUMMARY_LABEL
from app.llm.summary import OVERVIEW_SEARCH_QUERY, generate_patient_overview
from app.models import ChatConversation, ChatMessage, MessageSource, Therapist
from app.rag.retrieve import find_relevant_chunks
from app.schemas import ChatIn, ChatOut, ConversationOut, MessageOut, OverviewOut, SourceOut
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

    # Step 3: Find the most relevant chunks (filtered to THIS patient only)
    chunks = find_relevant_chunks(body.question, patient_id)

    # Step 4: Ask the AI to answer using only those chunks
    answer = answer_question(body.question, chunks)

    # Step 5: Save the question, the answer, and which sources were used
    db.add(ChatMessage(conversation_id=conversation.conversation_id, sender_type="therapist", message_text=body.question))
    ai_message = ChatMessage(conversation_id=conversation.conversation_id, sender_type="ai", message_text=answer)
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
    return ChatOut(conversation_id=conversation.conversation_id, answer=answer, sources=chunks_to_sources(chunks))


@router.post("/patients/{patient_id}/overview", response_model=OverviewOut)
def generate_overview(
    patient_id: int,
    request: Request,
    db: Session = Depends(get_db),
    therapist: Therapist = Depends(get_current_therapist),
):
    require_patient_access(db, therapist.therapist_id, patient_id)
    log_action(db, therapist.therapist_id, patient_id, "generate_overview", request)
    chunks = find_relevant_chunks(OVERVIEW_SEARCH_QUERY, patient_id, limit=15)
    return OverviewOut(summary=generate_patient_overview(chunks), label=AI_SUMMARY_LABEL, sources=chunks_to_sources(chunks))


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
