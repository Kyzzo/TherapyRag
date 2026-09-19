"""Patients + transfer. OWNER: Backend. Every {patient_id} route uses require_patient_access."""

from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from app.routers import not_implemented

router = APIRouter(prefix="/patients", tags=["patients"])


class TransferRequest(BaseModel):
    to_therapist_id: UUID
    note: str | None = None


@router.get("")
def list_my_patients():
    """Therapist: patients with an active assignment to me."""
    not_implemented()


@router.post("")
def create_patient():
    not_implemented()


@router.get("/{patient_id}")
def get_patient(patient_id: UUID):
    not_implemented()


@router.patch("/{patient_id}")
def update_patient(patient_id: UUID):
    not_implemented()


@router.post("/{patient_id}/transfer")
def transfer_patient(patient_id: UUID, body: TransferRequest):
    """Admin only. Closes the current assignment, opens the new one, audit-logged."""
    not_implemented()
