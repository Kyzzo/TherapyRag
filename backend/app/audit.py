"""
Records who accessed which patient. Required for sensitive health data.

Rule: store IDs and action names only, never patient text.
Owner: Backend Engineer + Integration/Security/QA
"""

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog


def log_action(db: Session, therapist_id: int, patient_id: int | None, action: str, request: Request | None = None) -> None:
    ip_address = request.client.host if request and request.client else None
    db.add(AuditLog(therapist_id=therapist_id, patient_id=patient_id, action=action, ip_address=ip_address))
    db.commit()
