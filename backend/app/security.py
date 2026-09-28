"""
Login, passwords, and "is this therapist allowed to see this patient?"

Owner: Backend Engineer (+ reviewed by Integration/Security/QA)
"""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.models import Therapist, TherapistPatientAccess

# Tells FastAPI to read the token from the "Authorization: Bearer <token>" header.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


# ---------- Passwords ----------

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


# ---------- Login tokens (JWT) ----------

def create_access_token(therapist_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(minutes=config.JWT_EXPIRE_MINUTES)
    return jwt.encode({"sub": str(therapist_id), "exp": expires}, config.JWT_SECRET, algorithm="HS256")


def get_current_therapist(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Therapist:
    """Add `therapist = Depends(get_current_therapist)` to any endpoint that requires login."""
    not_logged_in = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Your login is invalid or expired. Please log in again.",
    )
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=["HS256"])  # also checks expiry
    except jwt.PyJWTError:
        raise not_logged_in
    therapist = db.get(Therapist, int(payload["sub"]))
    if therapist is None:
        raise not_logged_in
    return therapist


# ---------- Patient access (MOST IMPORTANT CHECK) ----------

def require_patient_access(db: Session, therapist_id: int, patient_id: int) -> None:
    """
    Stops the request unless this therapist is currently assigned to this patient.
    Call this at the top of EVERY endpoint that touches patient data.
    """
    access = db.scalar(
        select(TherapistPatientAccess).where(
            TherapistPatientAccess.therapist_id == therapist_id,
            TherapistPatientAccess.patient_id == patient_id,
            TherapistPatientAccess.ended_at.is_(None),
        )
    )
    if access is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this patient.")
