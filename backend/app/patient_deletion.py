"""
Deleting a patient (admins only, see routers/patients.py).

All of the patient's clinical data is erased: documents, sessions, diagnoses, notes, chats, AI outputs
(and, in the router, the stored files and search chunks). The patients row itself stays as an
ANONYMIZED tombstone (no name, birth date, or contact details) so the audit log keeps working: audit
rows must point at an existing patient, and "who viewed / changed / deleted this patient, and when"
must survive the deletion.
"""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    AIOutput, ChatConversation, ChatMessage, Diagnosis, Document, MessageSource, Patient, TherapistNote, TherapistPatientAccess, TherapySession,
)

DELETING = "Deleting"  # cleanup started (files/chunks may be half gone); retrying the delete finishes it
DELETED = "Deleted"  # done: only the anonymized tombstone row is left
HIDDEN_STATUSES = (DELETING, DELETED)  # never shown or accessible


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

    # AuditLog is deliberately NOT in this list: the audit trail must outlive the patient's data.
    for model in (
        TherapistNote,
        Diagnosis,
        Document,
        TherapySession,
        TherapistPatientAccess,
    ):
        db.execute(delete(model).where(model.patient_id == patient_id))

    patient = db.get(Patient, patient_id)
    patient.name = f"Deleted patient #{patient_id}"
    patient.date_of_birth = None
    patient.contact_information = None
    patient.status = DELETED
