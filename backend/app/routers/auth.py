"""Who is signed in. Sign-up and sign-in themselves happen in Clerk (see security.py)."""

from fastapi import APIRouter, Depends

from app.models import Therapist
from app.schemas import TherapistOut
from app.security import get_current_therapist

router = APIRouter(prefix="/auth", tags=["Sign-in"])


@router.get("/me", response_model=TherapistOut)
def who_am_i(therapist: Therapist = Depends(get_current_therapist)):
    return therapist
