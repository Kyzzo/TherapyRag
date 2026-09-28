# Roles: Who Does What

Each role has **one main job**, **files it owns**, **things to learn in Week 1**, and **who it works with most**.
"Owning" a file means you're responsible for it. Others can still suggest changes through PRs.

---

## 👑 Team Leaders: Talan & Michael

**Main job:** Keep everyone moving in the same direction and make sure the final demo works end to end.

- Define requirements and say "yes/no" to scope changes
- Run the weekly plan and Friday demos
- Approve architecture decisions (e.g. "we use FastAPI, not Express")
- Unblock people and resolve conflicts between parts
- Keep the GitHub Project board up to date

**Owns:** `docs/`, `README.md`, the GitHub Project board
**Works with:** everyone

---

## 🎨 Frontend / UX Engineer

**Main job:** Build the screens therapists use.

| Build | File |
|-------|------|
| Login page | `frontend/src/pages/LoginPage.tsx` |
| Dashboard + patient list | `frontend/src/pages/DashboardPage.tsx` |
| Patient profile page | `frontend/src/pages/PatientPage.tsx` |
| Session timeline | `frontend/src/components/SessionTimeline.tsx` |
| Documents list, upload, viewer | `frontend/src/components/DocumentsPanel.tsx` |
| AI chat + citations | `frontend/src/components/ChatPanel.tsx` |
| AI overview display | `frontend/src/components/AiOverview.tsx` |
| Citation list under answers | `frontend/src/components/SourceList.tsx` |
| Private therapist notes | `frontend/src/components/NotesPanel.tsx` |
| All calls to the backend | `frontend/src/api.ts` |

**Learn in Week 1:** React basics (components, props, state), TypeScript basics, Tailwind classes, React Query `useQuery` / `useMutation`.
**Works with:** Backend (what each endpoint returns), LLM (how citations should look)

---

## 🗄️ Backend / Database Engineer

**Main job:** Build the server, the database tables, and the rules for who can see what.

| Build | File |
|-------|------|
| Database tables | `backend/app/models.py` |
| Data shapes for the API | `backend/app/schemas.py` |
| Login, tokens, access checks | `backend/app/security.py` |
| Patient, session, diagnosis endpoints | `backend/app/routers/patients.py` |
| Upload endpoint | `backend/app/routers/documents.py` |
| Chat history storage | `backend/app/routers/chat.py` (saving parts) |
| Therapist notes | `backend/app/routers/notes.py` |
| Audit logging | `backend/app/audit.py` |

**Learn in Week 1:** FastAPI tutorial (first 10 sections), SQLAlchemy 2.0 basics, what a foreign key is, how JWT login works.
**Works with:** Frontend (API contracts), Integration/QA (security tests), RAG (document metadata)

---

## 🔎 RAG / Retrieval Engineer

**Main job:** Turn documents into searchable chunks and find the right chunks for each question.

| Build | File |
|-------|------|
| Text extraction (PDF, DOCX, TXT) | `backend/app/rag/extract.py` |
| Cleaning + chunking | `backend/app/rag/chunking.py` |
| Embeddings | `backend/app/rag/embeddings.py` |
| Qdrant storage + **patient-filtered** search | `backend/app/rag/vector_store.py` |
| The full ingestion pipeline | `backend/app/rag/ingest.py` |
| Question → relevant chunks | `backend/app/rag/retrieve.py` |
| Retrieval evaluation | `evaluation/` |

**Learn in Week 1:** What embeddings are, the Qdrant quickstart, cosine similarity (just the idea), why we chunk.
**Works with:** LLM (what chunks look like), Backend (document table), QA (isolation tests)

---

## 🤖 LLM / AI Engineer

**Main job:** Make the AI give accurate, cautious, cited answers and summaries.

| Build | File |
|-------|------|
| System prompts + rules | `backend/app/llm/prompts.py` |
| Q&A with citations | `backend/app/llm/answer.py` |
| Patient overview / summary | `backend/app/llm/summary.py` |
| "Insufficient evidence" behavior | `prompts.py` + tests |
| Hallucination + prompt-injection tests | `evaluation/` + `backend/tests/` |

**Learn in Week 1:** The Anthropic Python SDK quickstart, what a system prompt is, prompt-engineering basics, what "hallucination" means.
**Works with:** RAG (chunk format), Frontend (how answers and citations are displayed), QA (safety tests)

---

## 🛡️ Integration / Security / QA Engineer

**Main job:** Make sure all the pieces work together safely, and prove it with tests.

| Build | File |
|-------|------|
| Docker setup | `docker-compose.yml`, `.env.example` |
| Fictional demo dataset | `data/demo/`, `backend/scripts/seed_demo_data.py` |
| Automated tests | `backend/tests/` |
| Patient-isolation tests (most important!) | `backend/tests/test_patient_access.py` |
| Auto-run tests on every PR | `.github/workflows/` (create in Week 2) |
| Security checklist + privacy review | `docs/SECURITY_CHECKLIST.md` (create in Week 6) |
| Performance tests | Week 7 |

**Learn in Week 1:** Docker + docker compose basics, pytest basics, OWASP Top 10 (just skim), GitHub Actions basics.
**Works with:** everyone, especially Backend (auth) and RAG (patient filter)

---

## Who talks to whom (the key "handshakes")

| Handshake | What you need to agree on | Agree by |
|-----------|--------------------------|----------|
| Frontend ↔ Backend | Exact JSON each endpoint returns (see `schemas.py` and `api.ts`) | Week 2 |
| Backend ↔ RAG | Document table fields and what metadata goes in Qdrant | Week 3 |
| RAG ↔ LLM | What a "chunk" dict looks like (`text`, `date`, `file_name`, …) | Week 3 |
| LLM ↔ Frontend | How citations appear (`[1]`) and how sources are listed | Week 4 |
| QA ↔ everyone | Every feature ships with at least one test | Always |
