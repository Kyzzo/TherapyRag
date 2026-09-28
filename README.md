# TheraRag

**A private assistant that helps therapists quickly understand a patient's history.**

A therapist picks a patient and asks a question in plain English, for example:

> "What recurring stressors has this patient mentioned in the past six sessions?"

TheraRag finds the most relevant parts of that patient's past session transcripts and clinical documents, then an AI writes a short answer **with citations** (like "Session, Sept 12, 2026") so the therapist can check the original record.

> ⚠️ The AI **helps review records**. It does **not** diagnose patients or replace clinical judgment.
> ⚠️ Use **fictional data only** during development. Never use real patient information.

---

## Start here (reading order)

| # | Read this | Why |
|---|-----------|-----|
| 1 | This README | What the project is and how to run it |
| 2 | [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | The big idea in plain English (what "RAG" means) |
| 3 | [docs/ROLES.md](docs/ROLES.md) | What **your** job is and which folders you own |
| 4 | [docs/ROADMAP.md](docs/ROADMAP.md) | Week-by-week tasks for the 8-week timeline |
| 5 | [docs/GLOSSARY.md](docs/GLOSSARY.md) | Look up any word you don't know |

---

## The big picture

```mermaid
flowchart TB
    Uploads[Uploaded Records] --> Ingest[Ingestion Pipeline]
    Frontend[Therapist Frontend] --> API[Backend API]
    Ingest --> Storage[Object Storage]
    Ingest --> Qdrant[Qdrant Vector Database]
    Ingest --> Postgres[PostgreSQL]
    API --> Storage
    API --> Qdrant
    API --> Postgres
    API --> LLM[LLM Service]
```

| Box | What it is (one sentence) |
|-----|---------------------------|
| **Therapist Frontend** | The website therapists click around in (React). |
| **Backend API** | The server that checks permissions and connects everything (FastAPI). |
| **Ingestion Pipeline** | Code that turns an uploaded file into searchable pieces. |
| **PostgreSQL** | Normal database: therapists, patients, sessions, chat history, etc. |
| **Qdrant** | "Search-by-meaning" database that stores text pieces as vectors. |
| **Object Storage** | Stores the original files (PDF, DOCX, TXT), like a private Dropbox. |
| **LLM Service** | The AI model (Claude) that writes answers from the retrieved text. |

---

## Folder map (who owns what)

```
TheraRag/
├── README.md                  ← you are here
├── docker-compose.yml         ← starts Postgres, Qdrant, MinIO        [Integration/QA]
├── .env.example               ← copy to .env; holds settings/secrets  [Integration/QA]
│
├── docs/                      ← plain-English guides                  [Team Leaders]
│
├── data/demo/                 ← FICTIONAL patient records for testing [Integration/QA]
├── evaluation/                ← test questions to measure AI quality  [RAG + LLM]
│
├── backend/                   ← Python server
│   ├── requirements.txt       ← Python packages to install
│   ├── app/
│   │   ├── main.py            ← starts the server, connects all routes [Backend]
│   │   ├── config.py          ← reads settings from .env               [Backend]
│   │   ├── database.py        ← connects to PostgreSQL                 [Backend]
│   │   ├── models.py          ← database tables                        [Backend]
│   │   ├── schemas.py         ← shapes of data sent to/from frontend   [Backend]
│   │   ├── security.py        ← login, passwords, "can you see this patient?" [Backend + QA]
│   │   ├── audit.py           ← records who looked at which patient    [Backend + QA]
│   │   ├── storage.py         ← saves/loads original files             [Backend]
│   │   ├── routers/           ← the API endpoints (URLs)               [Backend]
│   │   ├── rag/               ← extract → chunk → embed → store → search [RAG]
│   │   └── llm/               ← prompts + calls to the AI model        [LLM/AI]
│   ├── scripts/seed_demo_data.py ← fills the database with demo data   [Integration/QA]
│   └── tests/                 ← automated tests                        [Integration/QA + everyone]
│
└── frontend/                  ← React website
    └── src/
        ├── api.ts             ← every call to the backend lives here   [Frontend]
        ├── pages/             ← full screens (Login, Dashboard, Patient) [Frontend]
        └── components/        ← reusable pieces (Chat, Timeline, ...)  [Frontend]
```

---

## How to run it on your computer

### What to install first (once)

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) — runs the databases for you
- [Python 3.11+](https://www.python.org/downloads/)
- [Node.js 20+](https://nodejs.org/)
- An Anthropic API key (ask a team leader), which the AI answers need

### Step 1: Settings

```bash
cp .env.example .env
# Open .env and paste the API key into ANTHROPIC_API_KEY=
```

### Step 2: Start the databases

```bash
docker compose up -d
```

You can now open:
- Qdrant dashboard: http://localhost:6333/dashboard
- MinIO (file storage) console: http://localhost:9001 (login is in `.env`)

### Step 3: Start the backend

```bash
cd backend
python -m venv .venv
# Windows:   .venv\Scripts\activate
# Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt       # first time takes a few minutes
python -m scripts.seed_demo_data      # adds fictional therapists, patients, and sessions
uvicorn app.main:app --reload
```

Open **http://localhost:8000/docs** to see and try every API endpoint in your browser.

### Step 4: Start the frontend (in a second terminal)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** and log in with:
- Email: `demo@therarag.dev`
- Password: `demo1234`

### Step 5: Run the tests

```bash
cd backend
pytest
```

---

## Team rules (short version)

1. **Never commit `.env`** or any real patient data.
2. Work on a **branch**, then open a **Pull Request**. Someone else reviews it before it's merged.
3. Keep PRs small, ideally one feature at a time.
4. If you're stuck for more than 30 minutes, ask in the team chat.
5. Every Friday: demo what you built this week, even if it's rough.
