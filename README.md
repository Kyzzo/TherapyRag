# TherapyRag

A therapist patient-management system that uses retrieval-augmented generation (RAG) so a therapist can ask questions about a patient's own records and get cited answers — speeding up onboarding when a patient switches therapists, and making diagnosis records and session history easy to find.

> **Prototype on synthetic data only.** This is a course project. It is not HIPAA-compliant and must never be used with real patient information.

**Team:** Talan, Sylvie (leads) · Michael · Ryann · Joseph

## Read first

- [docs/DESIGN.md](docs/DESIGN.md) — architecture, schema, API contract, RAG/LLM design, security and test plan
- [docs/WEEKLY_DELIVERABLES.md](docs/WEEKLY_DELIVERABLES.md) — who does what, week by week

## Layout

```
backend/        FastAPI API, ingestion worker, Alembic migrations
  app/            routes (contracted stubs), config, db, access rule, worker
  rag/            parsing, chunking, embeddings, retrieval   (RAG role)
  llm/            client, prompts/, answer schema, Q&A       (LLM role)
  migrations/     schema from DESIGN.md section 6
  tests/
frontend/       React + TypeScript + Vite (therapist and patient interfaces)
eval/           RAG evaluation questions and runner
data/demo/      synthetic demo patients (NO real data)
docs/           design docs
```

## Run it (Docker, recommended)

```bash
cp .env.example .env        # then edit passwords/secret; add LLM_API_KEY when needed
docker compose up --build
```

| Service | URL |
|---|---|
| Web UI | http://localhost:5173 |
| API + interactive docs | http://localhost:8000/docs |
| PostgreSQL | localhost:5432 |

The `api` container applies migrations on start (`alembic upgrade head`). Most endpoints return `501 Not implemented` — that is the contract skeleton; fill them in per the weekly plan.

## Run without Docker

**Backend** (needs a local PostgreSQL 16 with the `pgvector` extension, and `DATABASE_URL` pointing at it):

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt                 # add -r requirements-rag.txt for parsing/embeddings/LLM
alembic upgrade head
uvicorn app.main:app --reload
```

**Frontend:**

```bash
cd frontend
npm install
npm run dev
```

## Tests and checks

```bash
cd backend  && ruff check . && pytest        # API tests need no database
cd frontend && npm run typecheck && npm run build
```

CI (`.github/workflows/ci.yml`) runs the same checks on every pull request.

## Working agreements

- Branch per feature; PR reviewed by one other person; CI must pass; no direct pushes to `main`.
- Interface changes (OpenAPI, schema, `retrieve()`, answer object) are announced to the affected role owner before merging.
- No real patient data, secrets, or API keys in commits. Logs never contain note text, questions, answers, or names.
- Schema changes only through Alembic migrations.

## Where each role starts

| Role | Start here |
|---|---|
| Frontend | `frontend/src/pages/`, `frontend/src/api/client.ts` |
| Backend/DB | `backend/app/routers/`, `backend/app/access.py`, `backend/migrations/` |
| RAG | `backend/rag/` (`retrieve()` signature is frozen in `rag/types.py` + `rag/retrieval.py`) |
| LLM | `backend/llm/` (`schemas.py` is the answer-object contract, `prompts/qa_v1.md`) |
| QA/Security | `backend/tests/test_isolation.py`, `eval/`, `data/demo/`, `.github/workflows/` |
