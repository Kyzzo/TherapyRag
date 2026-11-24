"""Admin routes: invitations and AI settings. In-memory SQLite; sign-in and the AI are faked."""

import pytest
from cryptography.fernet import Fernet
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import config
from app.database import Base, get_db
from app.llm.settings import load_llm_settings
from app.models import AISetting, AuditLog, Invitation, Therapist
from app.routers import admin as admin_router
from app.security import get_current_therapist

SECRET = "sk-test-SECRETKEY1234"
OLLAMA = {"provider": "openai_compatible", "base_url": "http://localhost:11434/v1",
          "answer_model": "llama3.1", "summary_model": "llama3.1"}


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(config, "SETTINGS_ENCRYPTION_KEY", Fernet.generate_key().decode())
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = Session(engine)
    boss = Therapist(name="Boss", email="boss@test.dev", role="admin")
    worker = Therapist(name="Worker", email="worker@test.dev")
    db.add_all([boss, worker])
    db.commit()

    app = FastAPI()
    app.include_router(admin_router.router)
    app.dependency_overrides[get_db] = lambda: db
    signed_in = {"who": boss.therapist_id}
    app.dependency_overrides[get_current_therapist] = lambda: db.get(Therapist, signed_in["who"])
    yield TestClient(app), db, signed_in, worker.therapist_id
    db.close()


def test_non_admins_get_403_everywhere(setup):
    client, _, signed_in, worker = setup
    signed_in["who"] = worker
    assert client.get("/admin/invitations").status_code == 403
    assert client.post("/admin/invitations", json={"email": "x@test.dev"}).status_code == 403
    assert client.get("/admin/therapists").status_code == 403
    assert client.get("/admin/ai-settings").status_code == 403
    assert client.put("/admin/ai-settings", json=OLLAMA).status_code == 403


# ---------- Invitations ----------

def test_invite_list_and_revoke(setup):
    client, db, *_ = setup
    made = client.post("/admin/invitations", json={"email": "  New@Test.dev ", "role": "therapist"})
    assert made.status_code == 201
    assert made.json()["email"] == "new@test.dev"  # trimmed and lowercased
    assert [i["email"] for i in client.get("/admin/invitations").json()] == ["new@test.dev"]

    revoked = client.delete(f"/admin/invitations/{made.json()['invitation_id']}").json()
    assert revoked["revoked_at"] is not None
    assert db.query(AuditLog).filter_by(action="invite_therapist").count() == 1
    assert db.query(AuditLog).filter_by(action="revoke_invitation").count() == 1


@pytest.mark.parametrize("body, status", [
    ({"email": "not-an-email"}, 422),
    ({"email": "a@test.dev", "role": "superuser"}, 422),
    ({"email": "WORKER@test.dev"}, 409),  # already has an account
])
def test_bad_invitations_are_rejected(setup, body, status):
    client, *_ = setup
    assert client.post("/admin/invitations", json=body).status_code == status


def test_no_duplicate_open_invitations_but_reinvite_after_revoke_works(setup):
    client, *_ = setup
    first = client.post("/admin/invitations", json={"email": "dup@test.dev"}).json()
    assert client.post("/admin/invitations", json={"email": "dup@test.dev"}).status_code == 409
    client.delete(f"/admin/invitations/{first['invitation_id']}")
    assert client.post("/admin/invitations", json={"email": "dup@test.dev"}).status_code == 201


def test_accepted_invitation_cannot_be_revoked(setup):
    client, db, *_ = setup
    made = client.post("/admin/invitations", json={"email": "used@test.dev"}).json()
    invitation = db.get(Invitation, made["invitation_id"])
    from datetime import datetime
    invitation.accepted_at = datetime.now()
    db.commit()
    assert client.delete(f"/admin/invitations/{made['invitation_id']}").status_code == 409


def test_therapist_list_shows_who_has_signed_in(setup):
    client, *_ = setup
    listed = client.get("/admin/therapists").json()
    assert {t["email"]: t["role"] for t in listed} == {"boss@test.dev": "admin", "worker@test.dev": "therapist"}
    assert all(t["signed_in"] is False for t in listed)


# ---------- AI settings ----------

def test_before_saving_settings_show_env_defaults(setup):
    client, *_ = setup
    shown = client.get("/admin/ai-settings").json()
    assert shown["source"] == "env"
    assert shown["answer_model"] == config.LLM_ANSWER_MODEL


def test_saved_key_is_encrypted_never_returned_and_used(setup):
    client, db, *_ = setup
    saved = client.put("/admin/ai-settings", json={**OLLAMA, "api_key": SECRET, "judge_live": True})
    assert saved.status_code == 200
    assert SECRET not in saved.text
    assert saved.json()["api_key_hint"] == "…1234"

    row = db.get(AISetting, 1)
    assert SECRET not in row.api_key_encrypted  # encrypted at rest
    llm = load_llm_settings(db)
    assert (llm.provider, llm.base_url, llm.answer_model, llm.api_key, llm.judge_live) == (
        "openai_compatible", "http://localhost:11434/v1", "llama3.1", SECRET, True
    )
    assert SECRET not in repr(llm)  # never ends up in logs


def test_blank_key_keeps_saved_key_and_clear_removes_it(setup):
    client, db, *_ = setup
    client.put("/admin/ai-settings", json={**OLLAMA, "api_key": SECRET})
    client.put("/admin/ai-settings", json={**OLLAMA, "answer_model": "qwen2.5"})  # no key: keep it
    assert load_llm_settings(db).api_key == SECRET
    assert load_llm_settings(db).answer_model == "qwen2.5"
    client.put("/admin/ai-settings", json={**OLLAMA, "clear_api_key": True})
    assert load_llm_settings(db).api_key is None  # local servers often need no key


def test_hosted_provider_without_saved_key_uses_the_env_key(setup):
    """No saved key -> api_key None, so LiteLLM reads the provider's key (OPENAI_API_KEY, ANTHROPIC_API_KEY...) from .env."""
    client, db, *_ = setup
    shown = client.put("/admin/ai-settings", json={"provider": "litellm", "answer_model": "anthropic/claude-sonnet-4-5",
                                                   "summary_model": "gpt-4o-mini"}).json()
    assert load_llm_settings(db).api_key is None
    assert shown["api_key_hint"] == "provider key from .env"


def test_saving_a_key_without_encryption_key_is_refused(setup, monkeypatch):
    client, *_ = setup
    monkeypatch.setattr(config, "SETTINGS_ENCRYPTION_KEY", "")
    response = client.put("/admin/ai-settings", json={**OLLAMA, "api_key": SECRET})
    assert response.status_code == 400
    assert "SETTINGS_ENCRYPTION_KEY" in response.json()["detail"]


@pytest.mark.parametrize("body", [
    {**OLLAMA, "provider": "made-up"},
    {**OLLAMA, "base_url": ""},  # a local model needs a URL
    {**OLLAMA, "base_url": "localhost:11434"},  # no http://
    {**OLLAMA, "answer_model": " "},
])
def test_invalid_settings_are_rejected(setup, body):
    client, *_ = setup
    assert client.put("/admin/ai-settings", json=body).status_code == 422


def test_unreadable_saved_key_falls_back_instead_of_crashing(setup, monkeypatch):
    client, db, *_ = setup
    client.put("/admin/ai-settings", json={**OLLAMA, "api_key": SECRET})
    monkeypatch.setattr(config, "SETTINGS_ENCRYPTION_KEY", Fernet.generate_key().decode())  # key was rotated
    assert load_llm_settings(db).api_key is None
    assert "re-enter" in client.get("/admin/ai-settings").json()["api_key_hint"]


def test_connection_test_uses_the_form_values_and_reports_errors(setup, monkeypatch):
    client, *_ = setup
    seen = {}

    def fake_ask(system_prompt, user_message, *, llm, purpose):
        seen.update(base_url=llm.base_url, model=llm.answer_model, key=llm.api_key)
        return '{"ok": true}'

    monkeypatch.setattr(admin_router, "ask_llm_json", fake_ask)
    result = client.post("/admin/ai-settings/test", json={**OLLAMA, "api_key": SECRET}).json()
    assert result["ok"] is True
    assert seen == {"base_url": "http://localhost:11434/v1", "model": "llama3.1", "key": SECRET}

    def broken(*args, **kwargs):
        raise ValueError("server not reachable")

    monkeypatch.setattr(admin_router, "ask_llm_json", broken)
    result = client.post("/admin/ai-settings/test", json=OLLAMA).json()
    assert result["ok"] is False
    assert "server not reachable" in result["message"]
