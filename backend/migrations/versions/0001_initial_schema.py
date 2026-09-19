"""initial schema (DESIGN.md section 6)

Revision ID: 0001
Revises:
Create Date: 2026-09-18
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

UPGRADE_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TYPE user_role     AS ENUM ('admin', 'therapist', 'patient');
CREATE TYPE doc_type      AS ENUM ('session_note','intake_form','diagnosis_record',
                                   'treatment_plan','assessment','discharge_summary',
                                   'patient_checkin','other');
CREATE TYPE ingest_status AS ENUM ('pending','processing','ready','failed');

CREATE TABLE firms (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name        text NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE users (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  firm_id        uuid NOT NULL REFERENCES firms(id),
  role           user_role NOT NULL,
  email          text NOT NULL,
  password_hash  text NOT NULL,
  display_name   text NOT NULL,
  is_active      boolean NOT NULL DEFAULT true,
  created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX users_email_uq ON users (lower(email));

CREATE TABLE patients (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  firm_id        uuid NOT NULL REFERENCES firms(id),
  user_id        uuid UNIQUE REFERENCES users(id),
  first_name     text NOT NULL,
  last_name      text NOT NULL,
  date_of_birth  date NOT NULL,
  status         text NOT NULL DEFAULT 'active' CHECK (status IN ('active','discharged')),
  created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE patient_assignments (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  patient_id     uuid NOT NULL REFERENCES patients(id),
  therapist_id   uuid NOT NULL REFERENCES users(id),
  started_at     timestamptz NOT NULL DEFAULT now(),
  ended_at       timestamptz,
  transferred_by uuid REFERENCES users(id),
  transfer_note  text
);
CREATE UNIQUE INDEX one_active_assignment
  ON patient_assignments (patient_id) WHERE ended_at IS NULL;

CREATE TABLE sessions (
  id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  patient_id           uuid NOT NULL REFERENCES patients(id),
  therapist_id         uuid NOT NULL REFERENCES users(id),
  session_date         timestamptz NOT NULL,
  duration_minutes     int,
  modality             text,
  shared_with_patient  boolean NOT NULL DEFAULT false,
  created_at           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX sessions_patient_date ON sessions (patient_id, session_date DESC);

CREATE TABLE documents (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  patient_id        uuid NOT NULL REFERENCES patients(id),
  session_id        uuid REFERENCES sessions(id),
  uploaded_by       uuid NOT NULL REFERENCES users(id),
  doc_type          doc_type NOT NULL,
  title             text NOT NULL,
  original_filename text NOT NULL,
  mime_type         text NOT NULL,
  storage_path      text NOT NULL,
  sha256            text NOT NULL,
  effective_date    date,
  ingest_status     ingest_status NOT NULL DEFAULT 'pending',
  ingest_error      text,
  created_at        timestamptz NOT NULL DEFAULT now(),
  UNIQUE (id, patient_id)
);
CREATE UNIQUE INDEX documents_dedupe ON documents (patient_id, sha256);

CREATE TABLE chunks (
  id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id    uuid NOT NULL,
  patient_id     uuid NOT NULL,
  session_id     uuid REFERENCES sessions(id),
  chunk_index    int  NOT NULL,
  content        text NOT NULL,
  token_count    int  NOT NULL,
  section_label  text,
  page_number    int,
  doc_type       doc_type NOT NULL,
  effective_date date,
  embedding      vector(384) NOT NULL,
  content_tsv    tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
  FOREIGN KEY (document_id, patient_id) REFERENCES documents(id, patient_id) ON DELETE CASCADE,
  UNIQUE (document_id, chunk_index)
);
CREATE INDEX chunks_patient   ON chunks (patient_id, effective_date);
CREATE INDEX chunks_embedding ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX chunks_tsv       ON chunks USING gin (content_tsv);

CREATE TABLE ai_summaries (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  patient_id       uuid NOT NULL REFERENCES patients(id),
  session_id       uuid REFERENCES sessions(id),
  kind             text NOT NULL CHECK (kind IN ('patient_overview','session_summary')),
  content          jsonb NOT NULL,
  source_chunk_ids uuid[] NOT NULL,
  model            text NOT NULL,
  prompt_version   text NOT NULL,
  status           text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','approved')),
  generated_by     uuid NOT NULL REFERENCES users(id),
  approved_by      uuid REFERENCES users(id),
  generated_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ai_queries (
  id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  patient_id          uuid NOT NULL REFERENCES patients(id),
  user_id             uuid NOT NULL REFERENCES users(id),
  question            text NOT NULL,
  response            jsonb NOT NULL,
  retrieved_chunk_ids uuid[] NOT NULL,
  model               text NOT NULL,
  prompt_version      text NOT NULL,
  latency_ms          int,
  created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE ingestion_jobs (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id  uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  status       ingest_status NOT NULL DEFAULT 'pending',
  attempts     int NOT NULL DEFAULT 0,
  locked_at    timestamptz,
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (
  id            bigserial PRIMARY KEY,
  user_id       uuid REFERENCES users(id),
  patient_id    uuid REFERENCES patients(id),
  action        text NOT NULL,
  resource_type text,
  resource_id   uuid,
  ip            inet,
  metadata      jsonb,
  created_at    timestamptz NOT NULL DEFAULT now()
);
"""

DOWNGRADE_SQL = """
DROP TABLE IF EXISTS audit_log, ingestion_jobs, ai_queries, ai_summaries, chunks, documents,
                     sessions, patient_assignments, patients, users, firms CASCADE;
DROP TYPE IF EXISTS ingest_status, doc_type, user_role;
"""


def upgrade() -> None:
    op.execute(UPGRADE_SQL)


def downgrade() -> None:
    op.execute(DOWNGRADE_SQL)
