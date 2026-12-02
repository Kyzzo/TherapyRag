"""Deployment safety and P2 fixes: production config check, rate limit, read-only access, migrations."""

from datetime import date

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import config, migrations, rate_limit
from app.database import Base, get_db
from app.models import Patient, Therapist, TherapistPatientAccess
from app.routers import documents, patients
from app.security import get_current_therapist, require_patient_access

GOOD = {
    "DATABASE_URL": "postgresql+psycopg://app:Str0ng-and-l0ng@postgres:5432/therarag",
    "S3_ACCESS_KEY": "storage-user",
    "S3_SECRET_KEY": "a-long-random-storage-secret",
    "CLERK_PUBLISHABLE_KEY": "pk_live_abc",
    "CLERK_SECRET_KEY": "sk_live_abc",
    "SETTINGS_ENCRYPTION_KEY": "x" * 44,
    "FRONTEND_URL": "https://therarag.example.org",
}


# ---------- Production config check ----------

def test_safe_production_settings_have_no_problems(monkeypatch):
    for name, value in GOOD.items():
        monkeypatch.setattr(config, name, value)
    assert config.problems_for_production() == []


@pytest.mark.parametrize("name, value, expected", [
    ("DATABASE_URL", "postgresql+psycopg://therarag:therarag@localhost:5432/therarag", "default password"),
    ("S3_SECRET_KEY", "therarag-secret", "S3_ACCESS_KEY"),
    ("CLERK_SECRET_KEY", "", "must be set"),
    ("CLERK_SECRET_KEY", "sk_test_abc", "development keys"),
    ("SETTINGS_ENCRYPTION_KEY", "", "SETTINGS_ENCRYPTION_KEY"),
    ("FRONTEND_URL", "http://localhost:5173", "https://"),
])
def test_each_unsafe_production_setting_is_reported(monkeypatch, name, value, expected):
    for key, good in GOOD.items():
        monkeypatch.setattr(config, key, good)
    monkeypatch.setattr(config, name, value)
    problems = config.problems_for_production()
    assert len(problems) == 1 and expected in problems[0]


def test_clerk_dev_keys_allowed_only_when_asked_for(monkeypatch):
    for key, good in GOOD.items():
        monkeypatch.setattr(config, key, good)
    monkeypatch.setattr(config, "CLERK_PUBLISHABLE_KEY", "pk_test_abc")
    monkeypatch.setattr(config, "CLERK_SECRET_KEY", "sk_test_abc")
    assert len(config.problems_for_production()) == 1
    monkeypatch.setattr(config, "ALLOW_CLERK_DEV_KEYS", True)
    assert config.problems_for_production() == []


@pytest.mark.parametrize("given, expected", [
    ("postgresql://u:p@postgres.railway.internal:5432/railway", "postgresql+psycopg://u:p@postgres.railway.internal:5432/railway"),
    ("postgres://u:p@host:5432/db", "postgresql+psycopg://u:p@host:5432/db"),
    ("postgresql+psycopg://u:p@host:5432/db", "postgresql+psycopg://u:p@host:5432/db"),  # already right
    ("sqlite://", "sqlite://"),
])
def test_host_database_urls_get_the_psycopg_driver(given, expected):
    assert config._with_psycopg_driver(given) == expected


# ---------- Rate limit ----------

def test_ai_requests_are_limited_per_therapist(monkeypatch):
    monkeypatch.setattr(config, "AI_REQUESTS_PER_HOUR", 2)
    rate_limit.reset()
    alice, bob = Therapist(therapist_id=1, name="A", email="a@x"), Therapist(therapist_id=2, name="B", email="b@x")
    rate_limit.limit_ai_requests(alice)
    rate_limit.limit_ai_requests(alice)
    with pytest.raises(HTTPException) as error:
        rate_limit.limit_ai_requests(alice)
    assert error.value.status_code == 429 and "minute" in error.value.detail
    rate_limit.limit_ai_requests(bob)  # counted separately
    rate_limit.reset()


# ---------- Read-only access ----------

@pytest.fixture
def read_only_setup(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = Session(engine)
    viewer, other = Therapist(name="Viewer", email="v@test.dev"), Therapist(name="Other", email="o@test.dev")
    alex = Patient(name="Alex", date_of_birth=date(1994, 3, 14))
    db.add_all([viewer, other, alex])
    db.flush()
    db.add(TherapistPatientAccess(therapist_id=viewer.therapist_id, patient_id=alex.patient_id, access_level="read_only"))
    db.commit()
    app = FastAPI()
    app.include_router(patients.router)
    app.include_router(documents.router)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_therapist] = lambda: db.get(Therapist, viewer.therapist_id)
    monkeypatch.setattr(documents.storage, "save_file", lambda path, data: None)
    monkeypatch.setattr(documents, "ingest_document_in_background", lambda document_id: None)
    yield TestClient(app), db, viewer, alex
    db.close()


def test_read_only_can_view_but_not_upload_or_transfer(read_only_setup):
    client, db, viewer, alex = read_only_setup
    assert client.get(f"/patients/{alex.patient_id}").status_code == 200
    assert client.get(f"/patients/{alex.patient_id}/documents").status_code == 200
    upload = client.post(f"/patients/{alex.patient_id}/documents", files={"file": ("a.txt", b"text", "text/plain")})
    assert upload.status_code == 403 and "read-only" in upload.json()["detail"]
    transfer = client.post(f"/patients/{alex.patient_id}/transfer", json={"email": "o@test.dev"})
    assert transfer.status_code == 403
    require_patient_access(db, viewer.therapist_id, alex.patient_id)  # plain access still fine


# ---------- Migrations ----------

HEAD = "0002"  # newest file in migrations/versions/

@pytest.fixture
def sqlite_engine(monkeypatch):
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    monkeypatch.setattr(migrations, "engine", engine)
    return engine


def test_migrations_create_every_table_on_an_empty_database(sqlite_engine):
    migrations.run_migrations()
    tables = set(inspect(sqlite_engine).get_table_names())
    assert set(Base.metadata.tables) <= tables
    with sqlite_engine.connect() as conn:
        assert conn.execute(text("select version_num from alembic_version")).scalar() == HEAD


def test_database_built_by_create_all_is_stamped_not_rebuilt(sqlite_engine):
    Base.metadata.create_all(sqlite_engine)  # how databases were made before migrations
    with sqlite_engine.begin() as conn:
        conn.execute(text("insert into patients (name, status) values ('Kept', 'active')"))
    migrations.run_migrations()
    migrations.run_migrations()  # running again changes nothing
    with sqlite_engine.connect() as conn:
        assert conn.execute(text("select name from patients")).scalars().all() == ["Kept"]
        assert conn.execute(text("select version_num from alembic_version")).scalar() == HEAD


def test_newer_migrations_add_columns_to_an_older_database(sqlite_engine):
    """A database at the baseline (before therapists.deactivated_at) gets the new column, keeping its rows."""
    from alembic import command
    cfg = migrations.alembic_config()
    with sqlite_engine.begin() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, migrations.BASELINE)
        conn.execute(text("insert into therapists (name, email, role, created_at) values ('Old', 'old@x.dev', 'therapist', CURRENT_TIMESTAMP)"))
    migrations.run_migrations()
    columns = {c["name"] for c in inspect(sqlite_engine).get_columns("therapists")}
    assert "deactivated_at" in columns
    with sqlite_engine.connect() as conn:
        assert conn.execute(text("select name from therapists")).scalars().all() == ["Old"]
