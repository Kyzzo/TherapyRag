# TheraRag

A private assistant that helps therapists understand a patient's history. A therapist asks a question, for example *"What recurring stressors has this patient mentioned?"* TheraRag finds the relevant parts of that patient's transcripts and records, and an AI answers **with citations** (e.g. "Session, Sept 12, 2026") so the therapist can verify.

> ⚠️ The AI helps review records. It does **not** diagnose or replace clinical judgment.
> ⚠️ **Fictional data only.** Never use real patient information.

## Docs

| Doc | Purpose |
|-----|---------|
| [docs/SETUP.md](docs/SETUP.md) | **Start here.** Every setup command, in order |
| [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | How RAG works, in plain English |
| [docs/ROLES.md](docs/ROLES.md) | Your job and the files you own |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Week-by-week tasks (8 weeks) |
| [docs/GLOSSARY.md](docs/GLOSSARY.md) | Definitions of terms |

## Architecture

```mermaid
flowchart TB
    Uploads[Uploaded Records] --> Ingest[Ingestion Pipeline]
    Frontend[Therapist Frontend] --> API[Backend API]
    Frontend --> Clerk[Clerk Sign-in]
    API --> Clerk
    Ingest --> Storage[Object Storage]
    Ingest --> Qdrant[Qdrant Vector Database]
    Ingest --> Postgres[PostgreSQL]
    API --> Storage
    API --> Qdrant
    API --> Postgres
    API --> LLM[LLM Service]
```

| Part | What it is |
|------|------------|
| Frontend | Website therapists use (React) |
| Clerk | Sign-up, sign-in, passwords, sessions (hosted service) |
| Backend API | Server that checks sign-in and permissions and connects everything (FastAPI) |
| Ingestion Pipeline | Turns uploaded files into searchable chunks |
| PostgreSQL | Regular database: therapists, patients, sessions, chats |
| Qdrant | Search-by-meaning database for text chunks |
| Object Storage | Original files (PDF, DOCX, TXT) |
| LLM Service | OpenAI model that writes answers from retrieved text |

## Folders

```
├── Phase1Talan/        Phase 1: ask an AI about a text file
├── Phase2Talan/        Phase 2: RAG over the demo records (no Docker)
├── docker-compose.yml  Starts Postgres, Qdrant, RustFS                [QA]
├── .env.example        Settings template → copy to .env               [QA]
├── docs/               Guides                                         [Leaders]
├── data/demo/          FICTIONAL patient records                      [QA]
├── evaluation/         Test questions for AI quality                  [RAG + LLM]
├── backend/
│   ├── app/
│   │   ├── main.py        Starts the server                          [Backend]
│   │   ├── config.py      Reads .env                                 [Backend]
│   │   ├── database.py    Postgres connection                        [Backend]
│   │   ├── models.py      Database tables                            [Backend]
│   │   ├── schemas.py     API data shapes                            [Backend]
│   │   ├── security.py    Clerk sign-in check + patient access checks [Backend + QA]
│   │   ├── audit.py       Logs who viewed which patient              [Backend + QA]
│   │   ├── storage.py     Saves/loads files                          [Backend]
│   │   ├── routers/       API endpoints                              [Backend]
│   │   ├── rag/           extract → chunk → embed → store → search   [RAG]
│   │   └── llm/           Prompts + AI calls                         [LLM]
│   ├── scripts/        Demo data loader                               [QA]
│   └── tests/          Automated tests                                [QA + all]
└── frontend/src/
    ├── api.ts          All backend calls                              [Frontend]
    ├── pages/          Sign-in, Sign-up, Dashboard, Patient           [Frontend]
    └── components/     Chat, Timeline, Documents, ...                 [Frontend]
```

## Team rules

1. Never commit `.env` or real patient data.
2. Work on a branch → open a Pull Request → a teammate reviews before merging.
3. Keep PRs small (one feature).
4. Stuck for 30+ minutes? Ask in team chat.
5. Demo your progress every Friday.
