# Roles

Owning a file means you're responsible for it. Others can still suggest changes via PRs.

| Person | Roles |
|--------|-------|
| Talan | Team Leader · RAG · LLM |
| Michael | Team Leader · Frontend · Backend |
| Sylvie | Frontend |
| Ryann | Backend |
| Joseph | LLM · QA |

## 👑 Team Leaders: Talan & Michael

Keep the team aligned and make sure the final demo works end to end.
- Define requirements; approve scope and architecture decisions
- Run Monday planning and Friday demos; keep the GitHub Project board current
- Unblock people and resolve conflicts between parts

**Owns:** `docs/`, `README.md`, project board · **Works with:** everyone

## 🎨 Frontend / UX Engineer: Sylvie & Michael

Build the screens therapists use. All files in `frontend/src/`.

| Build | File |
|-------|------|
| Sign-in / sign-up (Clerk's ready-made forms) + dashboard | `pages/SignInPage.tsx`, `pages/SignUpPage.tsx`, `pages/DashboardPage.tsx` |
| Patient list | `pages/DashboardPage.tsx` |
| Patient profile | `pages/PatientPage.tsx` |
| Session history / timeline | `components/SessionTimeline.tsx` |
| Record/document viewer + upload | `components/DocumentsPanel.tsx` |
| "Ask about this patient" chat | `components/ChatPanel.tsx` |
| Source/citation display | `components/SourceList.tsx` |
| AI patient summary | `components/AiOverview.tsx` |
| Private notes | `components/NotesPanel.tsx` |
| All backend calls | `api.ts` |
| Patient interface (stretch, see ROADMAP) | new pages in `pages/` |

Both interfaces (therapist and patient) use the same database through the same backend.

**Learn first:** React (components, props, state), TypeScript, Tailwind, React Query (`useQuery`, `useMutation`), Clerk's React components
**Works with:** Backend (endpoint data), LLM (citation display)

## 🗄️ Backend / Database Engineer: Ryann & Michael

Build the server, database tables, and access rules that connect the frontend to the database. All files in `backend/app/`.

| Build | File |
|-------|------|
| Database schema | `models.py` |
| API data shapes | `schemas.py` |
| Therapist accounts: check Clerk sign-in, link Clerk accounts to therapists, access checks | `security.py`, `routers/auth.py` |
| Patient + session CRUD, diagnoses | `routers/patients.py` |
| Document metadata + storage | `routers/documents.py`, `storage.py` |
| Chat history | `routers/chat.py` |
| Notes | `routers/notes.py` |
| Audit logging | `audit.py` |

**Changing a table:** the server creates missing tables on startup but can't change existing ones. After editing `models.py`, everyone runs `docker compose down -v` and reseeds. All data is fictional, so nothing is lost.

**Learn first:** FastAPI tutorial (first 10 sections), SQLAlchemy 2.0, foreign keys, how Clerk session tokens work
**Works with:** Frontend (API contract), QA (security tests), RAG (document metadata)

## 🔎 RAG / Retrieval Engineer: Talan

Turn documents into searchable chunks and find the right ones for each question. Files in `backend/app/rag/`.

| Build | File |
|-------|------|
| Document parsing (PDF, DOCX, TXT) | `extract.py` |
| Chunking strategy | `chunking.py` |
| Embedding generation | `embeddings.py` |
| Vector database + metadata filtering + **patient-specific** retrieval | `vector_store.py` |
| Ingestion pipeline | `ingest.py` |
| Similarity retrieval | `retrieve.py` |
| Retrieval evaluation | `evaluation/` |

**Learn first:** embeddings, Qdrant quickstart, cosine similarity (concept), why we chunk
**Works with:** LLM (chunk format), Backend (documents table), QA (isolation tests)

## 🤖 LLM / AI Engineer: Joseph & Talan

Make the AI give accurate, cautious, cited answers and summaries. Files in `backend/app/llm/`.

| Build | File |
|-------|------|
| Prompt templates | `prompts.py` |
| Patient-history Q&A, structured outputs, source attribution | `answer.py` |
| Session summaries + patient overview | `summary.py` |
| OpenAI calls | `client.py` |
| Hallucination prevention + "insufficient evidence" behavior | `prompts.py`, `answer.py`, tests in `evaluation/` |

**Learn first:** OpenAI Python SDK quickstart, system prompts, prompt engineering, hallucination
**Works with:** RAG (chunk format), Frontend (answer display), QA (safety tests)

## 🛡️ Integration / Security / QA Engineer: Joseph

Make sure everything works together safely, and prove it with tests.

| Build | File |
|-------|------|
| Integration + end-to-end tests, auth tests | `backend/tests/` |
| **Patient-data isolation tests** (most important) | `backend/tests/` |
| RAG evaluation dataset | `evaluation/` (with Talan) |
| Demo dataset | `data/demo/`, `backend/scripts/seed_demo_data.py` |
| Docker + environment config, deployment | `docker-compose.yml`, `.env.example`, Dockerfiles |
| Run tests on every PR | `.github/workflows/` |
| Error handling + logging review | across `backend/app/` |
| Performance tests | Week 7 |
| Security/privacy review | `docs/SECURITY_CHECKLIST.md` |

**Learn first:** Docker, pytest, OWASP Top 10 (skim), GitHub Actions
**Works with:** everyone, especially Backend (auth) and RAG (patient filter)

## Agreements between roles

| Between | Agree on | By |
|---------|----------|----|
| Frontend ↔ Backend | Endpoint JSON (`schemas.py` ↔ `api.ts`) | Week 2 |
| Backend ↔ RAG | Document fields + Qdrant metadata | Week 3 |
| RAG ↔ LLM | Chunk format (`text`, `date`, `file_name`, …) | Week 3 |
| LLM ↔ Frontend | Answer + citation format | Week 4 |
| QA ↔ everyone | Every feature ships with a test | Always |
