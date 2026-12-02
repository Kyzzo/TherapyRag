"""
Who is making this request, and is this therapist allowed to see this patient?

Clerk handles sign-up, sign-in, passwords, and sessions. The frontend sends Clerk's session token
with every request. This file checks the token, then finds the matching therapist in OUR database.
Patient access rules stay in our database (therapist_patient_access).

Owner: Backend Engineer (+ reviewed by Integration/Security/QA)
"""

import base64
import json
import urllib.error
import urllib.request
from datetime import datetime, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import config
from app.database import get_db
from app.models import Invitation, Patient, Therapist, TherapistPatientAccess
from app.patient_deletion import HIDDEN_STATUSES

# Tells FastAPI to read the token from the "Authorization: Bearer <token>" header.
bearer_scheme = HTTPBearer(auto_error=False)
_jwks_client: jwt.PyJWKClient | None = None


# ---------- Checking Clerk's session token ----------

def clerk_frontend_api(publishable_key: str) -> str:
    """The publishable key (pk_test_...) contains your Clerk app's address, base64-encoded."""
    encoded = publishable_key.split("_", 2)[2]
    return base64.b64decode(encoded + "=" * (-len(encoded) % 4)).decode().rstrip("$")


def _get_jwks_client() -> jwt.PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        if not config.CLERK_PUBLISHABLE_KEY.startswith("pk_"):
            raise RuntimeError("VITE_CLERK_PUBLISHABLE_KEY is missing from .env (see docs/SETUP.md)")
        # Clerk's public keys, used to check that a token really came from Clerk
        frontend_api = clerk_frontend_api(config.CLERK_PUBLISHABLE_KEY)
        _jwks_client = jwt.PyJWKClient(f"https://{frontend_api}/.well-known/jwks.json")
    return _jwks_client


def verify_clerk_token(token: str) -> str:
    """Returns the Clerk user ID if the token is valid. Raises jwt.PyJWTError otherwise."""
    signing_key = _get_jwks_client().get_signing_key_from_jwt(token)
    claims = jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        options={"require": ["exp", "nbf", "sub"]},  # also checks the token hasn't expired
        leeway=5,
    )
    # azp = the website that asked for the token. Only accept our own frontend.
    if claims.get("azp") and claims["azp"] != config.FRONTEND_URL:
        raise jwt.InvalidTokenError("Token was issued for a different website")
    return claims["sub"]


# ---------- Linking a Clerk account to our therapists table ----------

def fetch_clerk_profile(clerk_user_id: str) -> dict:
    """Name and email from Clerk's Backend API. Only called the first time someone signs in."""
    request = urllib.request.Request(
        f"https://api.clerk.com/v1/users/{clerk_user_id}",
        headers={"Authorization": f"Bearer {config.CLERK_SECRET_KEY}", "User-Agent": "therarag-backend"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        user = json.load(response)
    primary = next((e for e in user["email_addresses"] if e["id"] == user["primary_email_address_id"]), None)
    email = primary["email_address"] if primary else None
    return {
        "name": " ".join(filter(None, [user.get("first_name"), user.get("last_name")])) or email or "New therapist",
        "email": email,
        "email_verified": bool(primary and (primary.get("verification") or {}).get("status") == "verified"),
    }


def find_or_create_therapist(db: Session, clerk_user_id: str, profile: dict) -> Therapist:
    """
    Links a Clerk account to a row in our therapists table, using the VERIFIED email:
      - a therapist with that email exists (e.g. made by the seed script) -> link it
      - an admin invited that email -> create a therapist (no patients yet) with the invited role
      - otherwise -> refused: sign-up is invitation-only
    """
    if not (profile["email"] and profile["email_verified"]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Please verify your email address first.")
    email = profile["email"].strip().lower()
    therapist = db.scalar(select(Therapist).where(func.lower(Therapist.email) == email))
    if therapist is None:
        invitation = db.scalar(
            select(Invitation)
            .where(Invitation.email == email, Invitation.accepted_at.is_(None), Invitation.revoked_at.is_(None))
            .order_by(Invitation.invitation_id.desc())
        )
        if invitation is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This email hasn't been invited. Ask your practice admin for an invitation.",
            )
        therapist = Therapist(name=profile["name"], email=email, role=invitation.role)
        db.add(therapist)
        invitation.accepted_at = datetime.now(timezone.utc)
    therapist.clerk_user_id = clerk_user_id
    db.commit()
    db.refresh(therapist)
    return therapist


def get_current_therapist(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Therapist:
    """Add `therapist = Depends(get_current_therapist)` to any endpoint that requires sign-in."""
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Please sign in.")
    try:
        clerk_user_id = verify_clerk_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your sign-in is invalid or expired. Please sign in again.",
        )

    therapist = db.scalar(select(Therapist).where(Therapist.clerk_user_id == clerk_user_id))
    if therapist is None:  # first sign-in with this Clerk account
        try:
            profile = fetch_clerk_profile(clerk_user_id)
        except (urllib.error.URLError, KeyError):
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Could not reach Clerk. Try again.")
        therapist = find_or_create_therapist(db, clerk_user_id, profile)
    if therapist.deactivated_at is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Contact your practice admin.",
        )
    return therapist


def require_admin(therapist: Therapist = Depends(get_current_therapist)) -> Therapist:
    """Add `admin = Depends(require_admin)` to endpoints only admins may use."""
    if therapist.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admins only.")
    return therapist


# ---------- Patient access (MOST IMPORTANT CHECK) ----------

def require_patient_access(db: Session, therapist_id: int, patient_id: int, *, write: bool = False) -> str:
    """
    Stops the request unless this therapist is currently assigned to this patient.
    Call this at the top of EVERY endpoint that touches patient data.

    write=True for actions that change the patient's shared record (uploading records, transferring):
    therapists with access_level "read_only" may view, ask, and keep private notes, but not those.
    Returns the access level ("full" or "read_only").
    """
    access = db.scalar(
        select(TherapistPatientAccess).join(
            Patient, Patient.patient_id == TherapistPatientAccess.patient_id
        ).where(
            Patient.status.not_in(HIDDEN_STATUSES),
            TherapistPatientAccess.therapist_id == therapist_id,
            TherapistPatientAccess.patient_id == patient_id,
            TherapistPatientAccess.ended_at.is_(None),
        )
    )
    if access is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this patient.")
    if write and access.access_level == "read_only":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You have read-only access to this patient.")
    return access.access_level
