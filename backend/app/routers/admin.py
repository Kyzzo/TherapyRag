"""
Admin-only: invitations (sign-up is invitation-only), the therapist list, and AI model settings.
Every endpoint uses `require_admin`. Make the first admin with:  python -m scripts.make_admin <email>
"""

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from openai import OpenAIError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import log_action
from app.database import get_db
from app.llm.client import ask_llm_json
from app.llm.settings import (
    PROVIDERS,
    EncryptionKeyMissing,
    LLMSettings,
    encrypt_key,
    env_settings,
    key_hint,
    settings_from_row,
)
from app.models import AISetting, Invitation, Therapist
from app.schemas import (
    AISettingsIn,
    AISettingsOut,
    AITestOut,
    InvitationIn,
    InvitationOut,
    TherapistAdminOut,
)
from app.security import require_admin

router = APIRouter(prefix="/admin", tags=["Admin"])

ROLES = ("therapist", "admin")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------- Invitations ----------

@router.get("/invitations", response_model=list[InvitationOut])
def list_invitations(db: Session = Depends(get_db), admin: Therapist = Depends(require_admin)):
    return db.scalars(select(Invitation).order_by(Invitation.invitation_id.desc())).all()


@router.post("/invitations", response_model=InvitationOut, status_code=201)
def invite(body: InvitationIn, request: Request, db: Session = Depends(get_db), admin: Therapist = Depends(require_admin)):
    email = body.email.strip().lower()
    if not EMAIL.match(email):
        raise HTTPException(status_code=422, detail="That doesn't look like an email address.")
    if body.role not in ROLES:
        raise HTTPException(status_code=422, detail=f"Role must be one of: {', '.join(ROLES)}.")
    if db.scalar(select(Therapist).where(func.lower(Therapist.email) == email)):
        raise HTTPException(status_code=409, detail="A therapist with this email already has an account.")
    open_invite = db.scalar(
        select(Invitation).where(Invitation.email == email, Invitation.accepted_at.is_(None), Invitation.revoked_at.is_(None))
    )
    if open_invite:
        raise HTTPException(status_code=409, detail="This email already has an open invitation.")

    invitation = Invitation(email=email, role=body.role, invited_by=admin.therapist_id)
    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    log_action(db, admin.therapist_id, None, "invite_therapist", request)
    return invitation


@router.delete("/invitations/{invitation_id}", response_model=InvitationOut)
def revoke_invitation(
    invitation_id: int, request: Request, db: Session = Depends(get_db), admin: Therapist = Depends(require_admin)
):
    invitation = db.get(Invitation, invitation_id)
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation not found.")
    if invitation.accepted_at:
        raise HTTPException(status_code=409, detail="Already accepted: this person has an account now.")
    invitation.revoked_at = invitation.revoked_at or datetime.now(timezone.utc)
    db.commit()
    db.refresh(invitation)
    log_action(db, admin.therapist_id, None, "revoke_invitation", request)
    return invitation


@router.get("/therapists", response_model=list[TherapistAdminOut])
def list_therapists(db: Session = Depends(get_db), admin: Therapist = Depends(require_admin)):
    return [
        TherapistAdminOut(
            therapist_id=t.therapist_id, name=t.name, email=t.email, role=t.role, signed_in=t.clerk_user_id is not None
        )
        for t in db.scalars(select(Therapist).order_by(Therapist.name)).all()
    ]


# ---------- AI model settings ----------

def settings_out(row: AISetting | None) -> AISettingsOut:
    if row is None:  # nothing saved: show what .env is using
        env = env_settings()
        return AISettingsOut(
            source="env", provider=env.provider, base_url=env.base_url, answer_model=env.answer_model,
            summary_model=env.summary_model, judge_model=env.judge_model, judge_live=False,
            api_key_hint="from .env" if env.api_key else None,
        )
    return AISettingsOut(
        source="saved", provider=row.provider, base_url=row.base_url, answer_model=row.answer_model,
        summary_model=row.summary_model, judge_model=row.judge_model or row.answer_model, judge_live=row.judge_live,
        api_key_hint=key_hint(row.api_key_encrypted) or ("from .env" if row.provider == "openai" else None),
        updated_at=row.updated_at,
    )


def validate_settings(body: AISettingsIn) -> None:
    if body.provider not in PROVIDERS:
        raise HTTPException(status_code=422, detail=f"Provider must be one of: {', '.join(PROVIDERS)}.")
    if body.provider == "openai_compatible" and not (body.base_url or "").strip():
        raise HTTPException(status_code=422, detail="A local or OpenAI-compatible model needs a base URL.")
    if body.base_url and not body.base_url.strip().startswith(("http://", "https://")):
        raise HTTPException(status_code=422, detail="The base URL must start with http:// or https://.")
    if not body.answer_model.strip() or not body.summary_model.strip():
        raise HTTPException(status_code=422, detail="Enter a model name for answers and for summaries.")


@router.get("/ai-settings", response_model=AISettingsOut)
def get_ai_settings(db: Session = Depends(get_db), admin: Therapist = Depends(require_admin)):
    return settings_out(db.get(AISetting, 1))


@router.put("/ai-settings", response_model=AISettingsOut)
def save_ai_settings(
    body: AISettingsIn, request: Request, db: Session = Depends(get_db), admin: Therapist = Depends(require_admin)
):
    """
    api_key: leave empty to keep the saved key. clear_api_key=true removes it
    (provider "openai" then falls back to OPENAI_API_KEY from .env).
    """
    validate_settings(body)
    row = db.get(AISetting, 1) or AISetting(setting_id=1)
    row.provider = body.provider
    row.base_url = (body.base_url or "").strip() or None
    row.answer_model = body.answer_model.strip()
    row.summary_model = body.summary_model.strip()
    row.judge_model = (body.judge_model or "").strip() or None
    row.judge_live = body.judge_live
    row.updated_by = admin.therapist_id
    if body.clear_api_key:
        row.api_key_encrypted = None
    elif body.api_key:
        try:
            row.api_key_encrypted = encrypt_key(body.api_key.strip())
        except EncryptionKeyMissing as error:
            raise HTTPException(status_code=400, detail=str(error))
    db.add(row)
    db.commit()
    db.refresh(row)
    log_action(db, admin.therapist_id, None, "update_ai_settings", request)
    return settings_out(row)


@router.post("/ai-settings/test", response_model=AITestOut)
def test_ai_settings(body: AISettingsIn, db: Session = Depends(get_db), admin: Therapist = Depends(require_admin)):
    """
    Tries the settings in the form (before saving) with one tiny request to the ANSWER model.
    A blank key uses the saved key (or .env's for OpenAI). No patient data is sent.
    """
    validate_settings(body)
    saved = db.get(AISetting, 1)
    if body.clear_api_key:
        api_key = None
    elif body.api_key:
        api_key = body.api_key.strip()
    elif saved is not None:
        api_key = settings_from_row(saved).api_key
    else:
        api_key = env_settings().api_key
    if api_key is None and body.provider == "openai":
        api_key = env_settings().api_key
    llm = LLMSettings(
        provider=body.provider, answer_model=body.answer_model.strip(), summary_model=body.summary_model.strip(),
        judge_model=(body.judge_model or body.answer_model).strip(), api_key=api_key, base_url=(body.base_url or "").strip() or None,
    )
    try:
        reply = ask_llm_json('Reply with ONLY this JSON object: {"ok": true}', "Connection test.", llm=llm, purpose="answer")
    except (OpenAIError, ValueError) as error:
        # Provider error messages describe the request (bad key, unknown model, server down), not patient data.
        return AITestOut(ok=False, model=llm.answer_model, message=f"{type(error).__name__}: {str(error)[:300]}")
    return AITestOut(ok=True, model=llm.answer_model, message=f"Connected. The model replied: {reply.strip()[:100]}")
