# Setup

Run in **Git Bash**, in order. Requires Git, Python 3.11+, Node.js 20+, Docker Desktop.

## Phase 1

1. Clone the repo
   ```bash
   git clone https://github.com/Kyzzo/TherapyRag.git && cd TherapyRag
   ```
2. Create `.env` with your OpenAI key (replace `sk-...`)
   ```bash
   cp .env.example .env
   sed -i "s|^OPENAI_API_KEY=.*|OPENAI_API_KEY=sk-...|" .env
   ```
3. Create the venv (once) and activate it (every new terminal)
   ```bash
   python -m venv backend/.venv
   source backend/.venv/Scripts/activate
   ```
4. Install packages
   ```bash
   pip install openai python-dotenv
   ```
5. Run
   ```bash
   python Phase1Talan/ask.py
   ```

## Phase 2 (RAG, no Docker)

6. Install RAG packages, then run
   ```bash
   pip install sentence-transformers qdrant-client pypdf python-docx
   python Phase2Talan/ask.py
   python evaluation/run_retrieval_eval.py
   ```

## Full app (later phases)

Sign-in uses **Clerk**. A team leader sets it up once (see "Clerk setup" below) and shares the two keys and the demo password privately.

7. Add the Clerk keys to `.env` (replace `pk_test_...` and `sk_test_...`), then install backend packages (first time only)
   ```bash
   sed -i "s|^VITE_CLERK_PUBLISHABLE_KEY=.*|VITE_CLERK_PUBLISHABLE_KEY=pk_test_...|" .env
   sed -i "s|^CLERK_SECRET_KEY=.*|CLERK_SECRET_KEY=sk_test_...|" .env
   pip install -r backend/requirements.txt
   ```
   ```bash
   pip install -r backend/requirements.txt
   ```
8. Start databases (Docker Desktop must be open). Dashboards: Qdrant http://localhost:6333/dashboard, RustFS http://localhost:9001 (login in `.env`)
   ```bash
   docker compose up -d
   ```
9. Load demo data and start the backend → http://localhost:8000/docs
   ```bash
   cd backend
   python -m scripts.seed_demo_data
   uvicorn app.main:app --reload
   ```
10. In a **new terminal** (project folder), start the frontend → http://localhost:5173 (sign in as `demo@therarag.dev` with the shared demo password)
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
11. Run tests (optional, new terminal in project folder)
    ```bash
    cd backend && source .venv/Scripts/activate && pytest
    ```
12. Make yourself an admin (once). Admins see an **Admin** link on the dashboard: invite therapists and choose the AI model.
    ```bash
    cd backend
    python -m scripts.make_admin you@example.com
    ```
    If that email has no account yet, this creates an admin invitation instead: sign up with that email afterwards.

## Clerk setup (one person, once)

1. Create a free account at https://clerk.com and a new application named **TheraRag**, with **Email** and **Password** sign-in turned on.
2. **Dashboard → API keys:** copy the Publishable key (`pk_test_...`) and Secret key (`sk_test_...`). Share them in team chat, never in git.
3. **Dashboard → Users → Create user**, twice: `demo@therarag.dev` and `other@therarag.dev`, with the same password. Share the password in team chat.
4. **Dashboard → Access mode → Public**, then save. The app itself is invitation-only: an admin invites an email on the app's **Admin** page, and anyone else who creates a Clerk login is refused by the backend and gets no account. (Invite-only in Clerk also works, but then every person must be invited twice: in Clerk *and* in the app.)
5. **Dashboard → Configure → Protect → Rules → Device Trust → Manage**, turn **Enable** off, then save. Otherwise Clerk asks for an email code on each new browser, and the demo emails can't receive one.

The first time each demo account signs in, the backend links it to the matching therapist from the seed script. Anyone else needs an invitation from an admin (step 12, then the Admin page); invited accounts start with no patients until they add or are given one.

## AI model setup (admins, optional)

By default the app uses OpenAI with `OPENAI_API_KEY` from `.env`. On the **Admin** page an admin can instead:

- use the practice's **own OpenAI key** (stored encrypted; needs `SETTINGS_ENCRYPTION_KEY` in `.env`, see `.env.example`)
- use a **local model**: install [Ollama](https://ollama.com), run `ollama pull llama3.1`, pick "Local model" with the Ollama preset, enter `llama3.1`, and click **Test connection**
- turn on the **citation judge**, which double-checks every claim against its sources (slower, about twice the cost)

Local models are free and keep patient text on your machine, but small ones follow the strict JSON and citation rules less reliably. Check with `python evaluation/run_llm_checks.py` before relying on one.

## Notes

- **`.env`:** each teammate makes their own. It's git-ignored, so your keys aren't uploaded. Never put keys in `.env.example`. If a key leaks, delete it on the OpenAI or Clerk website and make a new one.
- **New terminal?** Re-activate first: `source backend/.venv/Scripts/activate`
- **Mac/Linux:** use `.venv/bin/activate` instead of `.venv/Scripts/activate`, and `sed -i ''` instead of `sed -i`
- **Stop:** `Ctrl + C` for servers, `docker compose down` for databases (`down -v` also wipes data)
- **Database changes:** the backend updates the tables itself on startup (migrations in `backend/migrations/`), so pulling new code never needs `down -v`. Changed `models.py`? Add a migration: see `backend/alembic.ini`.
- **Whole app in containers / hosting:** see [DEPLOYMENT.md](DEPLOYMENT.md).
- **`.env` made before Oct 13?** It has no Clerk lines, so step 7's `sed` does nothing. Add them first: `printf 'VITE_CLERK_PUBLISHABLE_KEY=\nCLERK_SECRET_KEY=\n' >> .env`
- **`No module named ...`:** the venv isn't active. Repeat step 3's `source` line.
- **Using a different AI model:** set `LLM_MODEL` (summaries) and `LLM_ANSWER_MODEL` (Q&A) in `.env`, and fill in that provider's key, e.g. `LLM_MODEL=anthropic/claude-sonnet-4-5` with `ANTHROPIC_API_KEY=...`. Restart the backend afterward. Model names: https://docs.litellm.ai/docs/providers. Before switching for real, run `python evaluation/run_llm_checks.py` on the new model and compare the scores. Old `.env` files with `OPENAI_MODEL` still work.
