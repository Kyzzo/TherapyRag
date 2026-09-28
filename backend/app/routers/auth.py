"""Login endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Therapist
from app.schemas import TherapistOut
from app.security import create_access_token, get_current_therapist, verify_password

router = APIRouter(prefix="/auth", tags=["Login"])


@router.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    """Send email (as 'username') + password. Get back a token to use on every other request."""
    therapist = db.scalar(select(Therapist).where(Therapist.email == form.username))
    if therapist is None or not verify_password(form.password, therapist.password_hash):
        # Same message either way, so attackers can't tell which emails exist.
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    return {"access_token": create_access_token(therapist.therapist_id), "token_type": "bearer"}


@router.get("/me", response_model=TherapistOut)
def who_am_i(therapist: Therapist = Depends(get_current_therapist)):
    return therapist
