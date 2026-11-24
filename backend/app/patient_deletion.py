from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    AIOutput, AuditLog, ChatConversation, ChatMessage, Diagnosis, Document, MessageSource, Patient, TherapistNote, TherapistPatientAccess, TherapySession,
)

def delete_patient_rows(db: Session, patient_id: int) -> None:
    conversation_ids = select(ChatConversation.conversation_id).where(
        ChatConversation.patient_id == patient_id
    )

    message_ids = select(ChatMessage.message_id).where(
        ChatMessage.conversation_id.in_(conversation_ids)
    )

    db.execute(delete(MessageSource).where(MessageSource.message_id.in_(message_ids)))
    db.execute(delete(AIOutput).where(AIOutput.patient_id == patient_id))
    db.execute(delete(ChatMessage).where(ChatMessage.conversation_id.in_(conversation_ids)))
    db.execute(delete(ChatConversation).where(ChatConversation.patient_id == patient_id))

    for model in (
        TherapistNote,
        Diagnosis,
        Document,
        TherapySession,
        TherapistPatientAccess,
        AuditLog,
    ):
        db.execute(delete(model).where(model.patient_id == patient_id))

    db.execute(delete(Patient).where(Patient.patient_id == patient_id))