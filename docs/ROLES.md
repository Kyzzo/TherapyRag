# Roles

Owning a file means you're responsible for it. Others can still suggest changes via PRs.

## 👑 Team Leaders: Talan & Michael

Keep the team aligned and make sure the final demo works end to end.
- Define requirements; approve scope and architecture decisions
- Run Monday planning and Friday demos; keep the GitHub Project board current
- Unblock people and resolve conflicts between parts

**Owns:** `docs/`, `README.md`, project board · **Works with:** everyone

## 🎨 Frontend / UX Engineer

Build the screens therapists use. All files in `frontend/src/`.

| Build | File |
|-------|------|
| Login | `pages/LoginPage.tsx` |
| Dashboard + patient list | `pages/DashboardPage.tsx` |
| Patient profile | `pages/PatientPage.tsx` |
| Session timeline | `components/SessionTimeline.tsx` |
| Documents (list, upload, view) | `components/DocumentsPanel.tsx` |
| AI chat | `components/ChatPanel.tsx` |
| Citations | `components/SourceList.tsx` |
| AI overview | `components/AiOverview.tsx` |
| Private notes | `components/NotesPanel.tsx` |
| All backend calls | `api.ts` |

**Learn first:** React (components, props, state), TypeScript, Tailwind, React Query (`useQuery`, `useMutation`)
**Works with:** Backend (endpoint data), LLM (citation display)

## 🗄️ Backend / Database Engineer

Build the server, database tables, and access rules. All files in `backend/app/`.

| Build | File |
|-------|------|
| Database tables | `models.py` |
| API data shapes | `schemas.py` |
| Login, tokens, access checks | `security.py` |
| Patients, sessions, diagnoses | `routers/patients.py` |
| Uploads | `routers/documents.py` |
| Chat history | `routers/chat.py` |
| Notes | `routers/notes.py` |
| Audit logging | `audit.py` |

**Learn first:** FastAPI tutorial (first 10 sections), SQLAlchemy 2.0, foreign keys, JWT login
**Works with:** Frontend (API contract), QA (security tests), RAG (document metadata)

## 🔎 RAG / Retrieval Engineer

Turn documents into searchable chunks and find the right ones for each question. Files in `backend/app/rag/`.

| Build | File |
|-------|------|
| Text extraction (PDF, DOCX, TXT) | `extract.py` |
| Cleaning + chunking | `chunking.py` |
| Embeddings | `embeddings.py` |
| Qdrant storage + **patient-filtered** search | `vector_store.py` |
| Ingestion pipeline | `ingest.py` |
| Question → relevant chunks | `retrieve.py` |
| Retrieval evaluation | `evaluation/` |

**Learn first:** embeddings, Qdrant quickstart, cosine similarity (concept), why we chunk
**Works with:** LLM (chunk format), Backend (documents table), QA (isolation tests)

## 🤖 LLM / AI Engineer

Make the AI give accurate, cautious, cited answers and summaries. Files in `backend/app/llm/`.

| Build | File |
|-------|------|
| Prompts + rules | `prompts.py` |
| Q&A with citations | `answer.py` |
| Patient overview | `summary.py` |
| OpenAI calls | `client.py` |
| Hallucination + prompt-injection tests | `evaluation/`, `backend/tests/` |

**Learn first:** OpenAI Python SDK quickstart, system prompts, prompt engineering, hallucination
**Works with:** RAG (chunk format), Frontend (answer display), QA (safety tests)

## 🛡️ Integration / Security / QA Engineer

Make sure everything works together safely, and prove it with tests.

| Build | File |
|-------|------|
| Docker + settings | `docker-compose.yml`, `.env.example` |
| Fictional demo data | `data/demo/`, `backend/scripts/seed_demo_data.py` |
| Tests (**patient isolation is most important**) | `backend/tests/` |
| Run tests on every PR | `.github/workflows/` (Week 2) |
| Security checklist | `docs/SECURITY_CHECKLIST.md` (Week 6) |
| Performance tests | Week 7 |

**Learn first:** Docker, pytest, OWASP Top 10 (skim), GitHub Actions
**Works with:** everyone, especially Backend (auth) and RAG (patient filter)

## Agreements between roles

| Between | Agree on | By |
|---------|----------|----|
| Frontend ↔ Backend | Endpoint JSON (`schemas.py` ↔ `api.ts`) | Week 2 |
| Backend ↔ RAG | Document fields + Qdrant metadata | Week 3 |
| RAG ↔ LLM | Chunk format (`text`, `date`, `file_name`, …) | Week 3 |
| LLM ↔ Frontend | Citation format (`[1]`) + source list | Week 4 |
| QA ↔ everyone | Every feature ships with a test | Always |
