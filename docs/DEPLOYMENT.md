# Deployment

Two ways to run the finished app. Both use the same containers from `docker-compose.yml`.

| | **A. Demo laptop** (recommended for the class demo) | **B. Hosted server** |
|---|---|---|
| Who can open it | Only that laptop | Anyone with the link |
| Clerk keys | Development (`pk_test_`/`sk_test_`) | Production instance (`pk_live_`/`sk_live_`) |
| HTTPS | Not needed (`localhost`) | Required |
| Extra work | None | Server, domain, HTTPS proxy, production secrets |

> ⚠️ **Fictional data only.** Record text is sent to the AI provider (OpenAI by default) without a healthcare data
> agreement, and the system is not HIPAA compliant. The site shows this notice on every page. Never load real patient records.

---

## A. Demo laptop

Needs Docker Desktop and the project `.env` (see [SETUP.md](SETUP.md)).

```bash
docker compose --profile app up -d --build   # first build takes a while: it bakes in the AI models
cd backend && python -m scripts.seed_demo_data && cd ..   # only on an empty database
```

Open **http://localhost:8080** and sign in as `demo@therarag.dev`.

- Port 8080 or 8000 already in use? Pick others: `WEB_PORT=8088 API_PORT=8001 PUBLIC_API_URL=http://localhost:8001 docker compose --profile app up -d --build`
- Stop: `docker compose --profile app down` (your data stays; `down -v` deletes it)
- The demo rehearsal checklist is at the bottom of this page.

---

## B. Hosted server

### 1. Server
A Linux VM with Docker, **4 GB RAM or more** (the AI models use about 1.5 GB), 20 GB disk.
Point two DNS names at it, e.g. `therarag.example.org` (site) and `api.therarag.example.org` (API).

### 2. HTTPS
Put a reverse proxy in front. With [Caddy](https://caddyserver.com) (gets certificates automatically), a `Caddyfile`:
```
therarag.example.org {
    reverse_proxy localhost:8080
}
api.therarag.example.org {
    reverse_proxy localhost:8000
}
```
Open ports 80 and 443 only. Postgres, Qdrant, and file storage are bound to loopback (`127.0.0.1` and `[::1]`) in `docker-compose.yml`
and must stay unreachable from outside.

### 3. Clerk production instance
In the Clerk dashboard, create the **production** instance for the app, add the domain, and copy its
`pk_live_…` / `sk_live_…` keys. Set **Access mode → Public**: the app itself is invitation-only (Admin page),
and Clerk "Invite-only" would make every therapist need two invitations. Turn off Device Trust as in SETUP.md.

### 4. `.env` on the server
Start from `.env.example` and change these. **The backend refuses to start in production while any default is left**
and prints exactly which ones.

```bash
APP_ENV=production
POSTGRES_PASSWORD=<long random>            # and the same in DATABASE_URL
DATABASE_URL=postgresql+psycopg://therarag:<same password>@localhost:5432/therarag
S3_ACCESS_KEY=<random>                    # file storage login
S3_SECRET_KEY=<long random>
VITE_CLERK_PUBLISHABLE_KEY=pk_live_...
CLERK_SECRET_KEY=sk_live_...
SETTINGS_ENCRYPTION_KEY=<python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())">
OPENAI_API_KEY=sk-...                      # or another provider's key, see .env.example
PUBLIC_WEB_URL=https://therarag.example.org      # the site, as the browser sees it
PUBLIC_API_URL=https://api.therarag.example.org  # the API, as the browser sees it (baked into the site at build time)
```
Generate random values with `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
Keep `.env` out of git (it is in `.gitignore`) and readable only by you: `chmod 600 .env`.

### 5. Start, seed, make an admin
```bash
docker compose --profile app up -d --build
docker compose exec api python -m scripts.seed_demo_data        # fictional demo data (optional)
docker compose exec api python -m scripts.make_admin you@example.com
```
Database migrations run automatically when the API starts (`backend/app/migrations.py`).

### 6. Updating
```bash
git pull
docker compose --profile app up -d --build    # rebuilds, restarts, and applies new migrations
```

### 7. Backups
Everything lives in three Docker volumes. At minimum back up the database daily:
```bash
docker compose exec -T postgres pg_dump -U therarag therarag | gzip > backup-$(date +%F).sql.gz
```
Also copy the `rustfs_data` volume (original files). Search chunks (`qdrant_data`) can be rebuilt by re-ingesting.

---

## Settings that matter in production

| Setting | Default | Notes |
|---|---|---|
| `APP_ENV` | `development` | `production` turns on the startup safety check and turns off `/docs` |
| `AI_REQUESTS_PER_HOUR` | `120` | Per therapist; protects the AI bill |
| `LLM_ANSWER_MODEL` / `LLM_SUMMARY_MODEL` | `gpt-4o` / same | Admins can change models on the Admin page |
| `RERANKER_ENABLED` | `true` | Retrieval eval: 77% → 100% with it |
| `WEB_PORT` / `API_PORT` | `8080` / `8000` | Host ports for the two containers |

## Pre-flight checklist (both options)
- [ ] `pytest` green and CI green on the PR being deployed
- [ ] `docker compose --profile app up -d --build` starts all five containers (`docker compose --profile app ps`)
- [ ] Sign in as each demo account: demo sees Alex + Jordan, other sees only Sam
- [ ] Upload a dated `.txt` transcript → `processed` → on the timeline → ask a question → cited answer
- [ ] Admin page: Test connection succeeds for the AI model
- [ ] (Hosted) `https://` works for both names; `http://<server>:5432` is NOT reachable; `/docs` returns 404
- [ ] (Hosted) a backup has been taken and restored once on another machine
