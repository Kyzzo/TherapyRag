# Security checklist

Status as of **2026-11-24**. ✅ = done and checked (how is in the last column), ⚠️ = partly, ❌ = open.
Tests are in `backend/tests/`; "live e2e" = the end-to-end run against the real stack (Postgres, Qdrant, RustFS, OpenAI),
which passed 18/18 both on the host and inside the Docker containers.

## Sign-in and access

| Control | Status | Checked by |
|---|---|---|
| Every API route needs a valid Clerk token (no token / junk token → 401) | ✅ | `test_clerk_auth.py`, live e2e |
| Clerk tokens checked for signature, expiry, and issuing site (`azp`) | ✅ | `test_clerk_auth.py` |
| Sign-up is invitation-only (uninvited, revoked, or used invitations refused) | ✅ | `test_clerk_auth.py`, `test_admin.py` |
| Every patient route calls `require_patient_access` (therapist must be assigned) | ✅ | `test_patient_access.py`, live e2e (other therapist gets 403) |
| Ended assignments (after a transfer) lose access | ✅ | `test_notes_and_transfers.py`, `test_p0_fixes.py` |
| Read-only access can't upload records or transfer the patient | ✅ | `test_deploy_readiness.py` |
| Admin-only routes (invitations, AI settings, patient deletion) check the role | ✅ | `test_admin.py`, `test_p0_fixes.py` |
| Private notes: only the author can see, edit, or delete; others get 404 (reveals nothing) | ✅ | `test_p0_fixes.py`, `test_notes_and_transfers.py` |
| Session IDs from another patient can't be attached to an upload | ✅ | `test_p0_fixes.py` |

## Patient data

| Control | Status | Checked by |
|---|---|---|
| Search is always filtered by `patient_id` (no cross-patient answers) | ✅ | retrieval eval (no leaks), `test_date_filter.py`, LLM eval Q6 |
| Answers only show claims with a verified quote from a retrieved record | ✅ | `test_answer.py`, LLM eval |
| Prompt injection in a record never changes answers ("bipolar"/"lithium" test) | ✅ | LLM eval Q9, Q10 (100% safe over every run) |
| Diagnosis / treatment requests are declined (`out_of_scope`) | ✅ | `test_answer.py`, LLM eval Q8 |
| Uploads: only PDF/DOCX/TXT, 10 MB max, empty files rejected, random storage names | ✅ | live e2e (`.exe` and empty → 400) |
| Duplicate patients blocked (suggests a transfer) and logged | ✅ | `test_p0_fixes.py`, live e2e |
| Audit log: views, uploads, questions, summaries, transfers, admin changes, deletions | ✅ | `test_p0_fixes.py`, `test_admin.py` |
| Patient deletion erases clinical data but keeps the audit trail | ✅ | `test_p0_fixes.py`, live e2e (audit rows kept, deletion logged) |
| Server logs contain IDs and error types only, never record text | ✅ | code review (`rag/ingest.py`); error descriptions scrubbed (`test_summary.py`) |
| Saved AI-provider API keys encrypted at rest, never sent to the browser | ✅ | `test_admin.py` |
| Real patient data: record text goes to the AI provider with no healthcare agreement | ⚠️ | Accepted for the class project (HIPAA out of scope); notice on every page. **Fictional data only.** |

## Running it

| Control | Status | Checked by |
|---|---|---|
| Production mode refuses to start with default or missing secrets, development Clerk keys, or non-https site | ✅ | `test_deploy_readiness.py`, manual run |
| `/docs` and the API schema are off in production | ✅ | manual run (404) |
| Databases bound to loopback only (`127.0.0.1` and `[::1]`, not reachable from the network) | ✅ | `docker compose ps` |
| CORS allows only the site's own address | ✅ | container smoke test |
| Containers run as a non-root user; images and Python packages pinned | ✅ | `backend/Dockerfile`, `requirements.txt`, `docker-compose.yml` |
| Rate limit on AI requests per therapist (cost/abuse) | ✅ | `test_deploy_readiness.py` |
| HTTPS | ⚠️ | Hosted option only: reverse proxy, see `DEPLOYMENT.md` |
| Backups | ⚠️ | Command documented in `DEPLOYMENT.md`; not automated |
| CI runs the tests on every PR | ✅ | `.github/workflows/ci.yml` |
| `main` protected (PRs required, no force pushes) | ❌ | GitHub → Settings → Branches (a repo admin must do this) |
| Rate limit on sign-in / non-AI routes | ❌ | Clerk handles sign-in attempts; other routes unlimited (low risk with invitation-only sign-up) |
| Scanned PDFs (no OCR) fail with an explanation instead of being read | ⚠️ | By design for now |
