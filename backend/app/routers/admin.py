"""
Admin-only: invitations (sign-up is invitation-only), therapists (role, deactivation), every patient and who
can open it (grant / end access), the audit log, and AI model settings.
Every endpoint uses `require_admin`. Make the first admin with:  python -m scripts.make_admin <email>
"""

import ipaddress
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from openai import OpenAIError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.audit import log_action
from app.database import get_db
from app.llm.client import ask_llm_json
from app.llm.settings import (
    HOSTED,
    PROVIDERS,
    EncryptionKeyMissing,
    LLMSettings,
    encrypt_key,
    env_settings,
    key_hint,
    settings_from_row,
)
from app.models import AISetting, AuditLog, Invitation, Patient, Therapist, TherapistPatientAccess
from app.patient_deletion import HIDDEN_STATUSES
from app.schemas import (
    AccessIn,
    AccessOut,
    AdminPatientOut,
    AuditLogOut,
    TherapistUpdateIn,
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


# ---------- Therapists ----------

def active_access():
    """Current (not ended) access rows of visible patients."""
    return (
        select(TherapistPatientAccess)
        .join(Patient, Patient.patient_id == TherapistPatientAccess.patient_id)
        .where(TherapistPatientAccess.ended_at.is_(None), Patient.status.not_in(HIDDEN_STATUSES))
    )


def therapist_out(db: Session, t: Therapist) -> TherapistAdminOut:
    count = db.scalar(
        select(func.count()).select_from(active_access().where(TherapistPatientAccess.therapist_id == t.therapist_id).subquery())
    )
    return TherapistAdminOut(
        therapist_id=t.therapist_id, name=t.name, email=t.email, role=t.role,
        signed_in=t.clerk_user_id is not None, active=t.deactivated_at is None, patient_count=count or 0,
    )


@router.get("/therapists", response_model=list[TherapistAdminOut])
def list_therapists(db: Session = Depends(get_db), admin: Therapist = Depends(require_admin)):
    return [therapist_out(db, t) for t in db.scalars(select(Therapist).order_by(Therapist.name)).all()]


@router.put("/therapists/{therapist_id}", response_model=TherapistAdminOut)
def update_therapist(
    therapist_id: int,
    body: TherapistUpdateIn,
    request: Request,
    db: Session = Depends(get_db),
    admin: Therapist = Depends(require_admin),
):
    """
    Change someone's role, or deactivate them when they leave (they can't use the app; their patient access
    rows are kept so reactivating restores it). Reassign their patients under Patients below.
    You can't change your own role or deactivate yourself, so the practice can't lose its last admin by accident.
    """
    therapist = db.get(Therapist, therapist_id)
    if therapist is None:
        raise HTTPException(status_code=404, detail="Therapist not found.")
    if therapist.therapist_id == admin.therapist_id and (
        (body.role is not None and body.role != therapist.role) or body.active is False
    ):
        raise HTTPException(status_code=400, detail="You can't change your own role or deactivate yourself.")
    if body.role is not None:
        if body.role not in ROLES:
            raise HTTPException(status_code=422, detail=f"Role must be one of: {', '.join(ROLES)}.")
        therapist.role = body.role
    if body.active is not None:
        therapist.deactivated_at = None if body.active else (therapist.deactivated_at or datetime.now(timezone.utc))
    db.commit()
    db.refresh(therapist)
    action = "deactivate_therapist" if body.active is False else "reactivate_therapist" if body.active else "update_therapist"
    log_action(db, admin.therapist_id, None, action, request)
    return therapist_out(db, therapist)


# ---------- Patients and access ----------

@router.get("/patients", response_model=list[AdminPatientOut])
def list_all_patients(db: Session = Depends(get_db), admin: Therapist = Depends(require_admin)):
    """Every patient in the practice, with who can currently open them."""
    patients = db.scalars(select(Patient).where(Patient.status.not_in(HIDDEN_STATUSES)).order_by(Patient.name)).all()
    rows = db.execute(
        active_access().add_columns(Therapist).join(Therapist, Therapist.therapist_id == TherapistPatientAccess.therapist_id)
        .order_by(TherapistPatientAccess.access_id)
    ).all()
    team: dict[int, list[AccessOut]] = {}
    for access, therapist in rows:
        team.setdefault(access.patient_id, []).append(AccessOut(
            access_id=access.access_id, therapist_id=therapist.therapist_id, name=therapist.name, email=therapist.email,
            access_level=access.access_level, assigned_at=access.assigned_at, therapist_active=therapist.deactivated_at is None,
        ))
    return [
        AdminPatientOut(
            patient_id=p.patient_id, name=p.name, date_of_birth=p.date_of_birth, status=p.status,
            care_team=team.get(p.patient_id, []),
        )
        for p in patients
    ]


@router.post("/patients/{patient_id}/access", response_model=AccessOut, status_code=201)
def grant_access(
    patient_id: int,
    body: AccessIn,
    request: Request,
    db: Session = Depends(get_db),
    admin: Therapist = Depends(require_admin),
):
    """Give a therapist access (e.g. a co-therapist, a supervisor with read-only access, or a replacement for
    someone who left). If they already have access, this changes its level."""
    patient = db.get(Patient, patient_id)
    if patient is None or patient.status in HIDDEN_STATUSES:
        raise HTTPException(status_code=404, detail="Patient not found.")
    therapist = db.scalar(select(Therapist).where(func.lower(Therapist.email) == body.email.strip().lower()))
    if therapist is None or therapist.deactivated_at is not None:
        raise HTTPException(status_code=400, detail="Enter the email of a therapist with an active account.")
    access = db.scalar(
        select(TherapistPatientAccess).where(
            TherapistPatientAccess.therapist_id == therapist.therapist_id,
            TherapistPatientAccess.patient_id == patient_id,
            TherapistPatientAccess.ended_at.is_(None),
        )
    )
    if access is None:
        access = TherapistPatientAccess(therapist_id=therapist.therapist_id, patient_id=patient_id)
        db.add(access)
    access.access_level = body.access_level
    db.commit()
    db.refresh(access)
    log_action(db, admin.therapist_id, patient_id, "grant_access", request)
    return AccessOut(
        access_id=access.access_id, therapist_id=therapist.therapist_id, name=therapist.name, email=therapist.email,
        access_level=access.access_level, assigned_at=access.assigned_at, therapist_active=True,
    )


@router.delete("/access/{access_id}", status_code=204)
def end_access(access_id: int, request: Request, db: Session = Depends(get_db), admin: Therapist = Depends(require_admin)):
    """Ends one therapist's access to one patient. The row is kept (ended), so the care-team history stays."""
    access = db.get(TherapistPatientAccess, access_id)
    if access is None or access.ended_at is not None:
        raise HTTPException(status_code=404, detail="No current access with that ID.")
    access.ended_at = datetime.now(timezone.utc)
    db.commit()
    log_action(db, admin.therapist_id, access.patient_id, "end_access", request)


# ---------- Audit log ----------

@router.get("/audit-log", response_model=list[AuditLogOut])
def audit_log(
    patient_id: int | None = None,
    therapist_id: int | None = None,
    action: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    admin: Therapist = Depends(require_admin),
):
    """Who did what, to which patient, and when. Newest first. Viewing it isn't logged."""
    query = (
        select(AuditLog, Therapist.name, Patient.name)
        .join(Therapist, Therapist.therapist_id == AuditLog.therapist_id)
        .outerjoin(Patient, Patient.patient_id == AuditLog.patient_id)
    )
    if patient_id is not None:
        query = query.where(AuditLog.patient_id == patient_id)
    if therapist_id is not None:
        query = query.where(AuditLog.therapist_id == therapist_id)
    if action:
        query = query.where(AuditLog.action == action)
    rows = db.execute(query.order_by(AuditLog.log_id.desc()).limit(limit).offset(offset)).all()
    return [
        AuditLogOut(
            log_id=log.log_id, timestamp=log.timestamp, action=log.action, therapist_id=log.therapist_id,
            therapist_name=therapist_name, patient_id=log.patient_id, patient_name=patient_name, ip_address=log.ip_address,
        )
        for log, therapist_name, patient_name in rows
    ]


# ---------- AI model settings ----------

def settings_out(row: AISetting | None) -> AISettingsOut:
    if row is None:  # nothing saved: show what .env is using
        env = env_settings()
        return AISettingsOut(
            source="env", provider=env.provider, base_url=env.base_url, answer_model=env.answer_model,
            summary_model=env.summary_model, judge_model=env.judge_model, judge_live=False,
            api_key_hint="provider key from .env" if env.provider in HOSTED else None,
        )
    return AISettingsOut(
        source="saved", provider=row.provider, base_url=row.base_url, answer_model=row.answer_model,
        summary_model=row.summary_model, judge_model=row.judge_model or row.answer_model, judge_live=row.judge_live,
        api_key_hint=key_hint(row.api_key_encrypted) or ("provider key from .env" if row.provider in HOSTED else None),
        updated_at=row.updated_at,
    )


# Cloud servers answer secret-bearing "metadata" requests at these addresses. The connection test would
# otherwise let an admin account (or whoever steals one) probe them. localhost stays allowed: Ollama / LM Studio.
METADATA_HOSTS = {"metadata", "metadata.google.internal", "metadata.azure.com", "100.100.100.200"}


def is_metadata_address(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower().rstrip(".")
    if host in METADATA_HOSTS:
        return True
    try:
        return ipaddress.ip_address(host).is_link_local  # 169.254.x.x, fe80::/10 (incl. 169.254.169.254)
    except ValueError:
        return False


def validate_settings(body: AISettingsIn) -> None:
    if body.provider not in PROVIDERS:
        raise HTTPException(status_code=422, detail=f"Provider must be one of: {', '.join(PROVIDERS)}.")
    if body.provider == "openai_compatible" and not (body.base_url or "").strip():
        raise HTTPException(status_code=422, detail="A local or OpenAI-compatible model needs a base URL.")
    if body.base_url and not body.base_url.strip().startswith(("http://", "https://")):
        raise HTTPException(status_code=422, detail="The base URL must start with http:// or https://.")
    if body.base_url and is_metadata_address(body.base_url.strip()):
        raise HTTPException(status_code=422, detail="That address isn't allowed for an AI server.")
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
    A blank key uses the saved key, else the provider's key from .env. No patient data is sent.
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
        api_key = None  # LiteLLM uses the provider's key from .env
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
