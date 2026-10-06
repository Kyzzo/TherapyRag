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

## Full app (later phases)

6. Install backend packages (~2 GB, first time only)
   ```bash
   pip install -r backend/requirements.txt
   ```
7. Start databases (Docker Desktop must be open). Dashboards: Qdrant http://localhost:6333/dashboard, MinIO http://localhost:9001 (login in `.env`)
   ```bash
   docker compose up -d
   ```
8. Load demo data and start the backend → http://localhost:8000/docs
   ```bash
   cd backend
   python -m scripts.seed_demo_data
   uvicorn app.main:app --reload
   ```
9. In a **new terminal** (project folder), start the frontend → http://localhost:5173 (login: `demo@therarag.dev` / `demo1234`)
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
10. Run tests (optional, new terminal in project folder)
    ```bash
    cd backend && source .venv/Scripts/activate && pytest
    ```

## Notes

- **`.env`:** each teammate makes their own. It's git-ignored, so your key isn't uploaded. Never put keys in `.env.example`. If a key leaks, delete it on the OpenAI website and make a new one.
- **New terminal?** Re-activate first: `source backend/.venv/Scripts/activate`
- **Mac/Linux:** use `.venv/bin/activate` instead of `.venv/Scripts/activate`, and `sed -i ''` instead of `sed -i`
- **Stop:** `Ctrl + C` for servers, `docker compose down` for databases (`down -v` also wipes data)
- **`No module named ...`:** the venv isn't active. Repeat step 3's `source` line.
