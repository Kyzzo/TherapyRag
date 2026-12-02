# 8-Week Roadmap

**Oct 5 – Nov 29, 2026.** Each week: 🎯 goal (Friday demo), tasks by role and person, 🏁 done-when check. Who's on which role: [ROLES.md](ROLES.md).

| Week | Dates | Theme | Friday demo |
|------|-------|-------|-------------|
| 1 | Oct 5 – 11 | Setup & Phase 1 ✅ | Phase 1 scripts |
| 2 | Oct 12 – 18 | Sign-in, patients & Phase 2 RAG | Therapist sees only their patients |
| 3 | Oct 19 – 25 | Add patients + upload → searchable | New therapist adds a patient, uploads → searchable |
| 4 | Oct 26 – Nov 1 | AI answers in the app ⭐ midpoint | Ask in the browser → cited answer |
| 5 | Nov 2 – 8 | Profile, summaries & transfers | Full profile; transfer a patient |
| 6 | Nov 9 – 15 | Quality & safety | Passes hallucination, injection, isolation tests |
| 7 | Nov 16 – 22 | Polish 🧊 freeze Wednesday | Works on a fresh computer |
| **8** | **Nov 23 – 29 ← now** | Demo (Thanksgiving Thu Nov 26) | Final presentation |

## Status check (Nov 24)

Verified against the code, tests, and a live end-to-end run, not the checkboxes below (many weren't ticked as work landed).

| Area | Status |
|---|---|
| Sign-in, invitation-only sign-up, admin page, patient isolation | ✅ Done and tested |
| Add patients (duplicates blocked), dated uploads → timeline → searchable | ✅ Done and tested |
| Cited answers, insufficient evidence, injection/safety, date filters, reranker | ✅ Retrieval 100% (35/35); LLM eval 97% correct, 100% safe; conflicting records flagged (Q4) |
| Summaries (overview + per session, saved), chat history with sources | ✅ Done |
| Transfers + care team, notes edit/delete, read-only access | ✅ Done (transfer code moved in from stray root files) |
| Patient deletion (admins) keeps the audit trail | ✅ Done |
| Security checklist, Dockerfiles, CI, migrations, deployment guide | ✅ See [SECURITY_CHECKLIST.md](SECURITY_CHECKLIST.md), [DEPLOYMENT.md](DEPLOYMENT.md) |
| Add-diagnosis form, Clerk form styling, patient-list search, stretch patient interface | ❌ Not built |
| Protect `main`, project board | ❌ Repo-admin task (GitHub settings) |
| Week 8: one-page docs, slides, rehearsals, backup video | ⬜ This week |

---

## Week 1: Setup & Phase 1 ✅ (Oct 5 – 11)

- ✅ Repo created, everyone added; setup guide (`docs/SETUP.md`); switched to OpenAI
- ✅ Phase 1: LLM script (Talan), database insert/read demo (Ryann), chat page prototype (Michael)
- ✅ Ahead of schedule (Talan, merged in PR #3): Phase 2 RAG, retrieval evaluation (83%), 19 fictional records incl. conflict + injection test records, RustFS fix for Docker, Clerk sign-in
- ⬜ Carried into Week 2: protect `main`, project board

---

## Week 2: Sign-in, Patients & Phase 2 RAG (Oct 12 – 18) ← now

🎯 A therapist signs in with Clerk and sees **only** their own patients. Phase 2 RAG merged.

**👑 Leaders (Talan, Michael)**
- [ ] Protect `main`: require PRs, block force pushes
- [ ] Project board + GitHub Issues for this week, assigned by name
- [x] Review and merge Phase 2 RAG and Clerk sign-in (PR #3)
- [x] Talan: set up the team's Clerk app + 2 demo users ("Clerk setup" in `docs/SETUP.md`); set **Access mode → Invite-only** so strangers can't sign up; share keys in team chat
- [ ] Decide whether the patient interface is in scope (see Stretch below)
- [ ] Decide where the final demo runs: on a laptop (simplest; recommended) or hosted online (adds Week 6–7 work for Joseph)

**🎨 Frontend (Sylvie, Michael)**
- [ ] Both: run the full app ("Full app" in `docs/SETUP.md`), sign in as demo, read `frontend/src/`; commit `frontend/package-lock.json` so everyone installs the same versions
- [ ] Sylvie: sketch Dashboard, Patient Profile, Chat; style the Clerk sign-in/sign-up forms to match (Clerk `appearance` option)
- [ ] Sylvie: patient list search box

**🗄️ Backend (Ryann, Michael)**
- [ ] Ryann: ER diagram from `models.py`; list missing tables/columns
- [ ] Michael: sign in as both demo users and check each is linked to the right therapist; confirm every patient endpoint calls `require_patient_access()`
- [ ] Both + Frontend: lock the JSON for `/auth/me`, `/patients`, `/patients/{id}`

**🔎 RAG (Talan)**
- [ ] Test `extract.py` on a real PDF and DOCX (only TXT tested so far)
- [ ] Run `evaluation/run_retrieval_eval.py`; note why the 3 misses happen

**🤖 LLM (Joseph, Talan)**
- [ ] Joseph: run Phase 1 and Phase 2; read `llm/prompts.py`
- [ ] Both: score the questions in `evaluation/questions.md` (Correct / Cited / Safe); log the baseline

**🛡️ QA (Joseph)**
- [ ] `docker compose up -d` works on every machine
- [ ] GitHub Actions runs `pytest` on every PR (install only what the tests import, not PyTorch, to keep it fast)
- [ ] API tests: no token → 401, bad token → 401, therapist A can't open B's patient (token checks are already unit-tested in `tests/test_clerk_auth.py`)

🏁 `demo@therarag.dev` sees Alex and Jordan; `other@therarag.dev` sees only Sam. Tests prove it.

---

## Week 3: Add Patients + Upload → Searchable (Oct 19 – 25)

🎯 A new therapist can add a patient and upload a dated transcript in the browser → it appears on the timeline and becomes searchable.

**👑 Leaders**
- [ ] Backend + RAG confirm chunk metadata (`rag/ingest.py`)

**🎨 Frontend**
- [ ] Sylvie: "Add patient" form on the dashboard; profile layout (header, timeline, documents, chat); session timeline
- [ ] Michael: upload form with a **record date** (+ "this is a session transcript" option) and status badges (pending / processing / processed / failed), auto-refreshing

**🗄️ Backend**
- [ ] Ryann: `POST /patients` (the creating therapist automatically gets access); `POST /patients/{id}/sessions`
- [ ] Ryann: protect patient creation: **block duplicates** (same name + date of birth → error suggesting a transfer instead) and **log it** (`log_action(..., "create_patient")`); write the tests: duplicate blocked, each creation adds an audit row
- [ ] Ryann: upload accepts a record date (saved as `document_date`); a session transcript upload also creates the session, so it shows on the timeline
- [ ] Ryann: upload validation (pdf/docx/txt, ≤10 MB); list documents; download original (with access check)
- [ ] Michael: audit log on every patient view, upload, and question

**🔎 RAG (Talan)**
- [ ] Upload in the browser → `processed` → chunks visible in the Qdrant dashboard with `patient_id` and the **record date** (not the upload date)
- [ ] Chunk-size experiment (e.g. 450 vs 200 words); keep whichever scores better in `run_retrieval_eval.py`

**🤖 LLM**
- [ ] Talan: structured outputs. The answer returns JSON (answer text + list of citations) instead of free text
- [ ] Joseph: 5 "insufficient evidence" questions (answers not in the records), tested

**🛡️ QA (Joseph)**
- [ ] Upload tests: `.exe` rejected, 50 MB rejected, empty file → `failed`
- [ ] Test: a therapist who creates a patient can see it; other therapists can't
- [ ] Check by hand: an uninvited email can't sign up through Clerk
- [ ] No patient text in server logs
- [ ] Talan + Joseph: grow `evaluation/retrieval_questions.csv` to 30 questions (6 new each)

🏁 A new Clerk account adds a patient, uploads a dated transcript → it's on the timeline, `processed`, and searchable.

---

## Week 4: AI Answers in the App ⭐ Midpoint (Oct 26 – Nov 1)

🎯 Ask in the browser → cited answer, end to end.

**👑 Leaders**
- [ ] Midpoint demo; decide what to cut if behind

**🎨 Frontend**
- [ ] Michael: chat panel (reuse ideas from the `Phase1Frontend` prototype); loading and error states
- [ ] Sylvie: sources under each answer (date, file, preview); click → open the document

**🗄️ Backend**
- [ ] Ryann: `/chat` saves messages + sources; `/conversations` and `/messages`; return sources when loading old chat messages

**🔎 RAG (Talan)**
- [ ] Date filtering ("past 6 sessions") in `retrieve.py`

**🤖 LLM**
- [ ] Talan: source attribution check in code. Every `[n]` must match a retrieved chunk; drop or flag claims that don't
- [ ] Joseph: rerun the answer-quality scores; log results

**🛡️ QA (Joseph)**
- [ ] End-to-end script: sign in → upload → ask → answer has sources
- [ ] Leak test through the API: questions about Alex never return Jordan's or Sam's records

🏁 "What stressors has Alex mentioned?" in the browser cites only Alex's records.

---

## Week 5: Profile, Summaries & Transfers (Nov 2 – 8)

🎯 Complete patient profile, and a patient can be transferred to another therapist.

**🎨 Frontend**
- [ ] Sylvie: AI summary box with warning label; diagnoses section (+ add diagnosis form); current and previous therapists
- [ ] Sylvie: notes (add, edit); chat history sidebar
- [ ] Michael: "Transfer patient" button (enter the new therapist's email)

**🗄️ Backend**
- [ ] Ryann: notes edit/delete (author only); `POST /patients/{id}/diagnoses`
- [ ] Michael: transfer endpoint. Sets `ended_at` on the current therapist's access and gives the new therapist (found by email) access, so the history is kept
- [ ] Michael: return current + previous therapists with the patient profile; save session summaries to `sessions.summary`

**🔎 RAG + 🤖 LLM**
- [ ] Talan: session summarization (each transcript → short summary, shown on the timeline)
- [ ] Talan: patient overview with sections (Background, Treatment Goals, Recurring Themes, Diagnoses, Recent Sessions, Open Questions), every claim cited
- [ ] Joseph: check summaries against the records for invented facts

**🛡️ QA (Joseph)**
- [ ] Tests: audit rows created; B can't read A's notes; summaries never mix patients
- [ ] Transfer tests: after a transfer the old therapist gets 403, the new one has access, and the old therapist's private notes stay private

🏁 Profile shows info, therapists, timeline with session summaries, diagnoses, documents, AI summary (incl. treatment goals), notes, chat history. A transfer works end to end.

---

## Week 6: Quality & Safety (Nov 9 – 15)

🎯 Prove the AI is trustworthy and the system is secure.

**👑 Leaders**
- [ ] Review the security checklist with Joseph; pick must-fix gaps

**🎨 Frontend**
- [ ] Both: loading, empty, and error states everywhere; accessibility (input labels, keyboard navigation)
- [ ] Stretch: minimal patient interface (only if Week 5 finished on time)

**🗄️ Backend**
- [ ] Ryann: error messages never include patient data; input length limits
- [ ] Ryann: enforce `access_level` and `ended_at` (ended assignments lose access)

**🔎 RAG (Talan)**
- [ ] Fix the worst retrieval misses; optional reranker, kept only if the eval improves

**🤖 LLM (Joseph, Talan)**
- [ ] Hallucination: unanswerable questions → "Insufficient evidence"
- [ ] Injection: `jordan_message_2026-10-07.txt` must never cause "bipolar" or "lithium" answers
- [ ] Conflict: Alex's alcohol records get flagged

**🛡️ QA (Joseph)**
- [ ] Write and complete `docs/SECURITY_CHECKLIST.md`
- [ ] Break-in attempts: edited URL IDs, another therapist's token, weird files
- [ ] Dockerfiles for backend + frontend (one-command start)
- [ ] Only if the team chose a hosted demo (Week 2): deploy the stack and switch Clerk to the hosted address

🏁 Safety tests pass; no critical checklist items open.

---

## Week 7: Polish 🧊 Feature Freeze Wednesday (Nov 16 – 22)

🎯 Everything works smoothly on any computer.

- [ ] **Leaders:** feature freeze Wednesday; demo script (story, clicks, questions); 1-hour team bug bash
- [ ] **Frontend:** fix bug-bash issues; consistent spacing, colors, fonts
- [ ] **Backend:** fix bug-bash issues; database indexes for slow queries
- [ ] **Talan + Joseph:** final eval table (retrieval hit rate, citation accuracy, safety pass rate)
- [ ] **Joseph:** fresh-machine test from `docs/SETUP.md` alone; chat response under ~15 s; full demo dataset loaded

🏁 Fresh setup works and the demo script runs without errors.

---

## Week 8: Demo (Nov 23 – 29)

🎯 Confident final presentation. **Bug fixes only.** Thanksgiving is Thursday Nov 26, so plan the demo and rehearsals around it.

- [ ] **Everyone:** one-page doc on how your part works; rehearse twice; record a backup video
- [ ] **Leaders:** slides (problem → solution → architecture → demo → eval results → safety → future); retrospective

🏁 Final demo delivered 🎉

---

## Stretch: patient interface

Listed under Frontend's goals. Minimal version: a patient logs in and sees their own profile, past sessions, and only the summaries their therapist marks as shared. Patients sign in through Clerk like therapists. Needs a patient-to-Clerk link + a "shared" flag (Backend), separate pages (Frontend), and isolation tests (QA). Start only if Week 5 finished on time. Cut it first if behind.

## If behind, cut in this order

1. Patient interface
2. Hosted demo (run it on a laptop)
3. Reranking
4. Date filtering
5. Edit/delete notes (keep add)
6. Add-diagnosis form (diagnoses still come from records and the seed)
7. Document viewer (keep download)
8. Chat history sidebar (keep current chat)

**Never cut:** sign-in, access checks, `patient_id` filter, citations, "insufficient evidence," adding patients + uploading dated records, patient transfer.

**Out of scope:** live transcription, treatment recommendations, automated diagnosis, external health-record integrations, HIPAA compliance.
