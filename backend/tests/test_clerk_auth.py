"""
Sign-in tests: checking Clerk tokens, and linking Clerk accounts to our therapists table.
No network needed: we make our own signing key and pretend it is Clerk's.
"""

import base64
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import config, security
from app.database import Base
from app.models import Therapist

FAKE_CLERK_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def fake_clerk_keys(monkeypatch):
    """Makes verify_clerk_token use our fake key instead of downloading Clerk's."""
    fake_client = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=FAKE_CLERK_KEY.public_key()))
    monkeypatch.setattr(security, "_get_jwks_client", lambda: fake_client)


def make_token(key=FAKE_CLERK_KEY, **overrides) -> str:
    now = int(time.time())
    claims = {"sub": "user_123", "exp": now + 60, "nbf": now - 5, "azp": config.FRONTEND_URL, **overrides}
    return jwt.encode(claims, key, algorithm="RS256")


def test_valid_token_returns_clerk_user_id():
    assert security.verify_clerk_token(make_token()) == "user_123"


def test_expired_token_is_rejected():
    with pytest.raises(jwt.PyJWTError):
        security.verify_clerk_token(make_token(exp=int(time.time()) - 60))


def test_token_for_another_website_is_rejected():
    with pytest.raises(jwt.PyJWTError):
        security.verify_clerk_token(make_token(azp="https://evil.example"))


def test_token_signed_by_someone_else_is_rejected():
    impostor_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(jwt.PyJWTError):
        security.verify_clerk_token(make_token(key=impostor_key))


def test_publishable_key_contains_clerk_address():
    key = "pk_test_" + base64.b64encode(b"clever-mole-12.clerk.accounts.dev$").decode().rstrip("=")
    assert security.clerk_frontend_api(key) == "clever-mole-12.clerk.accounts.dev"


# ---------- Linking Clerk accounts to therapists ----------

@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def test_first_sign_in_links_seeded_therapist_by_email(db):
    seeded = Therapist(name="Dr. Demo", email="demo@therarag.dev")
    db.add(seeded)
    db.commit()
    profile = {"name": "Demo", "email": "demo@therarag.dev", "email_verified": True}
    therapist = security.find_or_create_therapist(db, "user_abc", profile)
    assert therapist.therapist_id == seeded.therapist_id
    assert therapist.clerk_user_id == "user_abc"


def test_new_account_gets_a_therapist_with_no_patients(db):
    profile = {"name": "New Person", "email": "new@example.com", "email_verified": True}
    therapist = security.find_or_create_therapist(db, "user_new", profile)
    assert therapist.email == "new@example.com"
    assert db.query(Therapist).count() == 1


def test_unverified_email_cannot_sign_in(db):
    profile = {"name": "Sneaky", "email": "demo@therarag.dev", "email_verified": False}
    with pytest.raises(HTTPException) as error:
        security.find_or_create_therapist(db, "user_sneaky", profile)
    assert error.value.status_code == 403
