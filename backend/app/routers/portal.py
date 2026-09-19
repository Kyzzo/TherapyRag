"""Patient portal (role=patient). Only sessions/summaries marked shared_with_patient."""

from fastapi import APIRouter

from app.routers import not_implemented

router = APIRouter(prefix="/me", tags=["patient-portal"])


@router.get("/profile")
def my_profile():
    not_implemented()


@router.get("/sessions")
def my_sessions():
    not_implemented()
