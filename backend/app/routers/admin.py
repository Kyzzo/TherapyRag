"""Firm admin: therapist accounts and audit log."""

from uuid import UUID

from fastapi import APIRouter

from app.routers import not_implemented

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/therapists")
def list_therapists():
    not_implemented()


@router.post("/therapists")
def create_therapist():
    not_implemented()


@router.patch("/therapists/{therapist_id}")
def update_therapist(therapist_id: UUID):
    not_implemented()


@router.get("/audit-log")
def audit_log():
    not_implemented()
