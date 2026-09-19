# TherapyRag — Weekly Deliverables by Member

**Status:** Draft v0.1 · **Companion to:** [DESIGN.md](DESIGN.md) (section references like §6 point there) · **Team leads:** Talan, Sylvie

The milestone dates below are **internal planning targets, not official deadlines.** The Phase 1 and Phase 2 due dates in Canvas take precedence; add them to the table below once confirmed and adjust the plan if any land earlier.

## 1. Milestones

| Date (Fri) | Milestone | Design-doc phase |
|---|---|---|
| Sep 18 | Design doc reviewed, repo created | 0 — Define |
| **Oct 16** | **Working prototype:** login → open patient → upload a note → ask a question → cited answer | 1 — Walking skeleton |
| **Nov 13** | **Core features and database complete** (MVP items M1–M8 in §2 of the design doc). Feature freeze after this date | 2 — Core features |
| **Nov 27** | **Testing and improvements complete** (falls in Thanksgiving week; see Week 10) | 3 — Hardening |
| **Dec 4** | **Final build complete** (tagged release, runs from a clean machine with `docker compose up`) | 3/4 |
| **Dec 11** | **Documentation, website, and presentation complete** (last day of classes) | 4 — Demo |

| Canvas item | Official due date |
|---|---|
| Phase 1 | *TBD — check Canvas* |
| Phase 2 | *TBD — check Canvas* |

## 2. Who owns what

Roles and owners are as proposed in the design doc. Where two people share a role, this plan splits it by function so nobody is waiting on someone else to guess what to do. **Confirm the "?" assignments at the next meeting.**

| Member | Primary role | Secondary | Also owns |
|---|---|---|---|
| **Sylvie** | **1 · Frontend/UX** (lead) | — | Project website; presentation co-lead |
| **Michael** | **2 · Backend/Database** (lead: schema, auth, CRUD, API) | 1 · Frontend (patient portal, admin screens) | Final OpenAPI spec |
| **Ryann** | **2 · Backend** (documents, storage, ingestion worker, transfer) | 4 · LLM (structured outputs, citation validation, insufficient-evidence logic) · 5 · QA (repo, Docker, CI) | Repo owner |
| **Talan?** | **3 · RAG/Retrieval** (lead) | 4 · LLM (prompts, Q&A, summaries) | Technical report lead; presentation co-lead |
| **Joseph** | **5 · Integration/Security/QA** (lead) | — | Demo dataset, eval set, final test report |

> **Load warning:** Ryann has the heaviest September–October (backend + CI/Docker + LLM plumbing) and Joseph's role is light until data and endpoints exist. If Joseph has capacity, hand him Docker/CI (Week 1) and the LLM structured-output tests (Week 4) so Ryann isn't the bottleneck.

## 3. Weekly rhythm

- **Monday:** 15-minute stand-up — what's each person's deliverable this week, what do they need from someone else?
- **Friday:** everyone demos or shows their deliverable (a screenshot, a passing test, a query result — anything real). Unfinished items are named out loud and re-planned, not silently carried over.
- **Pull requests:** every deliverable lands via a PR reviewed by one other person. Interface changes (OpenAPI, schema, `retrieve()`, answer schema) are announced to the affected owner *before* merging.
- **Documentation as you go:** each member keeps a short notes file in `docs/` for their area (decisions made, how to run it, known issues). The technical report in Weeks 11–12 is assembled from these, not written from memory.

---

## 4. Week-by-week plan

### Week 0 · Sep 14–18 · Define *(this week)*
**Done when:** design doc reviewed and open decisions answered; repo exists with everyone invited.

| Member | Deliverables |
|---|---|
| Sylvie | Review DESIGN.md §3 (users/access) and §7 (API) from the UI's point of view; list any screens or fields missing |
| Michael | Review DESIGN.md §6 (schema) and flag changes before it becomes a migration |
| Ryann | **Create GitHub repo** (branch protection on `main`, PR template, `.gitignore`, `.env.example`, folder layout from §13); invite all members |
| Talan | Lead the decision meeting on DESIGN.md §14 (stack, LLM provider, owners); record answers in the doc |
| Joseph | Read §10–§11; list questions on the security/testing plan |

### Week 1 · Sep 21–25 · Contracts frozen, environments running
**Done when:** every person can run the project skeleton locally; the four hand-off contracts are frozen.

| Member | Deliverables |
|---|---|
| Sylvie *(R1)* | Wireframes for every screen (login, dashboard, patient list, profile, timeline, document viewer, upload, Ask chat, overview, patient portal); React + TS + Vite scaffold committed; pick component library |
| Michael *(R2)* | FastAPI skeleton; Alembic set up; **migration 001** with core tables (`firms`, `users`, `patients`, `patient_assignments`, `sessions`); OpenAPI skeleton published |
| Ryann *(R5, R4)* | `docker-compose.yml` (`db` with pgvector, `api`, `web`); CI (lint + pytest); with Talan, **freeze the answer-object schema** (§9.2) |
| Talan *(R3)* | **Freeze `retrieve()` / `RetrievedChunk`** (§8.3); pick embedding model and confirm it runs locally; parser spike on one sample PDF and DOCX; short chunking ADR |
| Joseph *(R5)* | Test plan (what is tested at which layer, per §11); demo-dataset spec (personas, scenarios, canary facts, the transfer patient, the injection document); pytest + Playwright folders set up |

### Week 2 · Sep 28–Oct 2 · Foundations
**Done when:** a user can log in; a document can be uploaded and a job is queued; text can be parsed and chunked.

| Member | Deliverables |
|---|---|
| Sylvie *(R1)* | App shell and routing; login page and auth context; patient-list page — all against a **mock API** generated from OpenAPI |
| Michael *(R2)* | Auth: login/logout/`me`, Argon2, cookie sessions; seed therapists/admin; **access-rule function** (§3) as one shared dependency; patients CRUD + assignments |
| Ryann *(R2, R4)* | `POST /patients/{id}/documents` with file storage, type/size validation, SHA-256 dedupe; `ingestion_jobs` table and worker skeleton that claims jobs; **LLM client wrapper** (provider-agnostic, key via env) |
| Talan *(R3)* | Parsers for TXT, PDF, DOCX returning text with page/heading info; **chunker v0** (headings then size); unit tests on all three formats |
| Joseph *(R5)* | Demo dataset **patients 1–2** (10+ synthetic documents each, hand-reviewed for realism); isolation-test harness skeleton (two patients, canary strings) |

### Week 3 · Oct 5–9 · Pipeline end-to-end
**Done when:** an uploaded document becomes searchable chunks in Postgres.

| Member | Deliverables |
|---|---|
| Sylvie *(R1)* | Patient profile page and session timeline (mock → real endpoints as Michael's land) |
| Michael *(R2)* | Sessions CRUD; frontend switched from mock to real auth/patients endpoints |
| Ryann *(R2)* | Worker runs **parse → chunk → embed → write chunks**; document status endpoint; failed-parse handling with a readable error |
| Talan *(R3, R4)* | Embedding generation + pgvector inserts; **`retrieve()` v0** with the mandatory `patient_id` filter; `qa_v1` prompt draft tested against a fixture of `RetrievedChunk`s |
| Joseph *(R5)* | Seed script for the demo dataset; integration tests for auth, patients, sessions (all three roles, 401/403/404 cases); write down the logging rule (no note text, questions, or names in logs) |

### Week 4 · Oct 12–16 · **PROTOTYPE (Oct 16)**
**Done when:** live demo of the walking skeleton — *log in → open a patient → upload a TXT → wait for "ready" → ask a question → see an answer with citations.* Ugly is fine; end-to-end is not optional.

| Member | Deliverables |
|---|---|
| Sylvie *(R1)* | Upload UI with status polling; basic "Ask about this patient" chat; basic citation display (source title + date) |
| Michael *(R2)* | `POST /patients/{id}/ask` route: access check, audit-log write, calls retrieval + LLM services; fix any contract mismatches surfaced by integration |
| Ryann *(R4)* | **Structured answer parsing, citation validation, and the insufficient-evidence gate** (§9.3 layers 1, 3, 4) wired into `/ask` |
| Talan *(R3, R4)* | `qa_v1` running against the real LLM with real retrieved chunks; run the whole flow on the demo data and log the rough edges |
| Joseph *(R5)* | First end-to-end smoke test; **first canary isolation test running in CI**; demo dataset patients 3–4 |

> **Prototype checkpoint (Fri Oct 16):** if any step in the flow doesn't work, the following week's feature work pauses until it does.

### Week 5 · Oct 19–23 · Retrieval quality, documents, audit
**Done when:** retrieval is hybrid and filterable; the document viewer works; sensitive actions are audited.

| Member | Deliverables |
|---|---|
| Sylvie *(R1)* | Document list + viewer; **clicking a citation opens the source passage**; document-type filters |
| Michael *(R2)* | Documents `GET`/file/`DELETE` with authorization; patient **transfer endpoint** (closes/opens assignments, audit-logged); admin therapist endpoints |
| Ryann *(R2, R4)* | Audit-log middleware for every patient-data read, upload, AI query, transfer, failed login; summary scaffolding: `ai_summaries` persistence and `POST /sessions/{id}/summary` route |
| Talan *(R3)* | **Hybrid search** (vector + full-text, reciprocal-rank fusion); metadata filters (doc type, date range, session); section-aware **chunker v1** |
| Joseph *(R5)* | Demo dataset **complete** (~6 patients, incl. transfer patient, sparse-records patient, injection document); **eval set v0** (~20 Q/A pairs with gold sources) and the runner script |

### Week 6 · Oct 26–30 · Summaries
**Done when:** session summaries and patient overviews can be generated, reviewed, and approved.

| Member | Deliverables |
|---|---|
| Sylvie *(R1)* | Patient overview panel; session-summary view; **draft / approve** flow and "AI-generated — verify against source" labeling |
| Michael *(R1, R2)* | Approve endpoint (`POST /summaries/{id}/approve`), `GET /patients/{id}/summary`; patient-portal UI: profile + shared sessions |
| Ryann *(R2, R4)* | Summary generation persistence with `prompt_version` and `source_chunk_ids`; regeneration when new documents finish ingesting (or on-demand button, per the §14 decision) |
| Talan *(R3, R4)* | `session_summary_v1` and `patient_overview_v1` prompts (map-reduce over sessions/documents); breadth retrieval `fetch_patient_chunks()` |
| Joseph *(R5)* | **Run eval v0 as a baseline** (recall@k, citation accuracy, refusal accuracy) and publish the numbers; add transfer scenarios to isolation tests |

### Week 7 · Nov 2–6 · Admin, transfer UI, first hardening
**Done when:** all MVP screens exist; RLS is enforcing the access rule in the database.

| Member | Deliverables |
|---|---|
| Sylvie *(R1)* | Transfer UI and admin therapist management; loading / empty / error states on every screen; UX polish pass 1 |
| Michael *(R2, R1)* | Postgres **row-level security** policies (with Ryann); finish any remaining patient-portal screens |
| Ryann *(R2, R5)* | Per-transaction `SET LOCAL app.current_user_id`; RLS integrated into the DB session layer; RLS tests with Joseph |
| Talan *(R3)* | Tune chunk size/overlap and the relevance threshold using the eval set (record before/after numbers); stretch: re-ranking |
| Joseph *(R5)* | **Eval set v1** (40–60 Q/A incl. unanswerable questions and cross-patient traps); Playwright E2E for the main therapist flow |

### Week 8 · Nov 9–13 · **CORE FEATURES COMPLETE (Nov 13)** · feature freeze
**Done when:** MVP items M1–M8 all work end-to-end. After Nov 13, only bug fixes, tests, and polish — no new features (stretch items need a leads' OK).

| Member | Deliverables |
|---|---|
| Sylvie *(R1)* | Any missing screens; responsive check (laptop + phone width); accessibility pass (keyboard, contrast, labels) |
| Michael *(R2)* | API cleanup: pagination, consistent error shape, input validation; **final OpenAPI spec** committed |
| Ryann *(R2, R4, R5)* | Error handling for LLM timeouts/failures and ingestion retries; verify **one-command startup** (`docker compose up` + seed) on a clean checkout |
| Talan *(R3, R4)* | Freeze retrieval parameters and prompts (`*_v1` final unless eval shows a defect); review summary quality against the demo data |
| Joseph *(R5)* | Full regression run across unit/integration/isolation/E2E; **bug triage list** with severities and owners |

### Week 9 · Nov 16–20 · Testing and improvements
**Done when:** no open P1 bugs; security and performance checks have been run and their findings filed.

| Member | Deliverables |
|---|---|
| Sylvie *(R1)* | Fix UI bugs from triage; **usability test** with 2–3 classmates on the demo data; apply the findings |
| Michael *(R2)* | Bug fixes; query-plan review and indexes for patient list and retrieval; confirm targets in §11 (patient list < 500 ms) |
| Ryann *(R2, R5)* | Security fixes: login rate-limit/lockout, CSRF, session expiry, upload safety; logging filter proving no PHI in logs |
| Talan *(R3, R4)* | Eval-driven improvements (`v2` prompts/chunking only where the numbers justify it); **start the technical report** (architecture, RAG, and LLM sections) |
| Joseph *(R5)* | Performance tests (ingest time, `/ask` p50/p95, list latency); **security review** against §10, incl. prompt-injection test documents; E2E suite in CI |

### Week 10 · Nov 23–27 · Testing wrap-up *(Thanksgiving week — plan for a short week)*
Thanksgiving is Thu Nov 26 and the Nov 27 date is right after it. **Aim to finish everything by Wed Nov 25** and treat Nov 27 as slack, not a working day.

**Done when:** all P1/P2 bugs closed; final test results recorded.

| Member | Deliverables |
|---|---|
| Sylvie | Close remaining UI bugs; **start the project website** (structure + content plan) |
| Michael | Close remaining backend/database bugs; write the database/API section of the report |
| Ryann | Close remaining ingestion/LLM/security bugs; write the ingestion + deployment section of the report |
| Talan | Finish the RAG/LLM report sections; confirm final eval numbers with Joseph |
| Joseph | **Test summary:** isolation 100% pass, eval metrics vs. targets (§11 "definition of done"), performance results, known issues |

### Week 11 · Nov 30–Dec 4 · **FINAL BUILD (Dec 4)**
**Done when:** a tagged release (`v1.0`) that starts from a clean machine with one command and passes every automated test.

| Member | Deliverables |
|---|---|
| Sylvie | Website build (architecture, features, screenshots, team); UI final polish; **capture screenshots/screen-recordings** for report and slides |
| Michael | Release-blocker bug fixes only; final schema/migrations check (fresh DB → migrate → seed works); database documentation |
| Ryann | **Cut the `v1.0` release**; final `README` (setup, env vars, how to run, how to seed); Docker verified on a second machine |
| Talan | Technical report full draft; presentation outline and demo script |
| Joseph | Final full test run on the release candidate; sign-off list; clean-machine install test; final test report |

> **Code freeze Mon Nov 30:** only release-blocking bugs merge, and each needs a lead's approval.

### Week 12 · Dec 7–11 · **DOCUMENTATION AND PRESENTATION (Dec 11)**
**Done when:** report, website, and presentation submitted; demo rehearsed twice.

| Member | Deliverables |
|---|---|
| Sylvie | Website live and reviewed; presentation slides (product, UI, user flow); co-lead rehearsals |
| Michael | Slides: database + API design; proofread the technical report |
| Ryann | Slides: ingestion, deployment, and security; verify the demo environment; **record a backup demo video** in case live demo fails |
| Talan | Final technical report submitted; slides: RAG + LLM design and evaluation results; co-lead rehearsals |
| Joseph | Slides: testing, isolation, and evaluation; final demo data reset; prepare live Q&A on limitations (synthetic data, not HIPAA-compliant) |

---

## 5. Risks and buffers

| Risk | Mitigation |
|---|---|
| **Frontend blocked by backend** | Sylvie builds against the OpenAPI-generated mock API from Week 2; Michael's endpoints replace mocks one by one |
| **LLM work blocked by retrieval** | Talan/Ryann develop prompts against a fixture of `RetrievedChunk`s until real retrieval lands (Week 3) |
| **Prototype slips past Oct 16** | Cut scope to TXT-only upload and a bare chat box — the walking skeleton is what matters; PDF/DOCX polish can follow |
| **Ryann overloaded** (3 roles) | Hand Docker/CI to Joseph in Week 1 if he has capacity; revisit the split at the Week 4 checkpoint |
| **LLM API cost or outage** | Cache demo answers for rehearsals; keep the LLM behind the wrapper so a fallback provider can be swapped in; record a backup demo video (Week 12) |
| **Thanksgiving week** | Plan to finish by Nov 25; treat Nov 27 as slack |
| **Feature creep after Nov 13** | Feature freeze; stretch items (re-ranking, OCR, check-in notes, audit-log viewer) only if a lead approves and the core tests are green |
| **Someone unavailable** | Every role has a named backup in §2; PR reviews spread knowledge — no one owns a module alone |
| **Real patient data sneaks in** | Synthetic data only, everywhere (§10); reviewer checks data in every PR that touches `data/demo/` |
