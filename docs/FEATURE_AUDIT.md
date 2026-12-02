# TheraRag: feature map, audit findings, and test checklist

Audit date: 2026-12-02, branch `deploy/railway-vercel` (commit 84523fa).
Live: site https://therarag.vercel.app, API https://api-production-65283352.up.railway.app

## Status: everything below is fixed on branch `fix/audit-findings`

Each finding in part 3 names its fix. One finding was kept on purpose: L3 (the duplicate-patient message), because
telling a therapist to ask for a transfer is the intended behavior. The live site still has the old behavior until
the branch is merged and deployed. H1 needs a backend restart: on startup the backend adds the missing Qdrant index.

Tests after the fixes: backend 186 / 186 (33 new, in `backend/tests/test_audit_fixes.py`, plus 1 new migration test);
frontend type-check and build pass; `npm audit` reports 0 vulnerabilities.

## How this was tested

| What | Result |
|---|---|
| Backend test suite (`cd backend && pytest -q`) | 152 / 152 pass |
| Frontend type-check + production build (`npm run build`) | passes |
| `npm audit --omit=dev` | 2 high (react-router, see L6) |
| End-to-end harness: real FastAPI app over HTTP, SQLite, in-memory Qdrant, fake AI | 22 / 28 checks pass; the 6 failures are bugs below |
| Live API without sign-in (all endpoints, forged tokens, CORS, docs) | all correct |
| Live Qdrant Cloud collection config + one read-only filtered query | found H1 |
| Live frontend bundle | same code as this branch |

Not tested: signed-in flows on the live site. I didn't sign in to your production deployment or write data there.
Part 4 is the checklist for doing that yourself.

---

## 1. Features and where they live

| # | Feature | UI (where to click) | API | Code |
|---|---|---|---|---|
| F1 | Sign in / sign up (Clerk) | `/sign-in`, `/sign-up` | none (Clerk) | `SignInPage.tsx`, `security.py` |
| F2 | Invitation-only accounts | Sign up with an email an admin invited | first API call links the Clerk user | `security.find_or_create_therapist` |
| F3 | Who am I / role | Admin link on dashboard if admin | `GET /auth/me` | `routers/auth.py` |
| F4 | My patients list | Dashboard `/` | `GET /patients` | `routers/patients.py` |
| F5 | Add patient (+ duplicate block) | Dashboard, **+ Add Patient** | `POST /patients` | same |
| F6 | Delete patient (admin, tombstone) | Dashboard, **Delete patient** (admins) | `DELETE /patients/{id}` | `patient_deletion.py` |
| F7 | Patient profile header | `/patients/{id}` | `GET /patients/{id}` (audited) | `PatientPage.tsx` |
| F8 | Diagnoses (read only) | Profile, Diagnoses card | `GET /patients/{id}/diagnoses` | seeded only |
| F9 | Upload document (+ record date) | Profile, Documents card | `POST /patients/{id}/documents` | `routers/documents.py` |
| F10 | Ingestion (extract, chunk, embed, store) | Status badge pending → processed / failed, polls every 3 s | background task | `rag/ingest.py` |
| F11 | Open the original file | Click a file name or a source | `GET /documents/{id}/file` (audited) | `api.openDocument` |
| F12 | Session timeline | Profile, Session Timeline | `GET /patients/{id}/sessions` | made by transcript uploads |
| F13 | AI session summary | Timeline, **Summarize with AI** | `POST/GET /patients/{id}/sessions/{sid}/summary`, `GET .../session-summaries` | `llm/summary.py` |
| F14 | AI patient overview | Profile, AI Overview, **Generate** | `POST/GET /patients/{id}/overview` | `llm/summary.py` |
| F15 | Ask about this patient (RAG Q&A) | Chat panel (right) | `POST /patients/{id}/chat` | `routers/chat.py`, `llm/answer.py` |
| F16 | Citation checking (quotes verified in code) | `[n]` markers + Sources list | inside F13–F15 | `llm/citations.py` |
| F17 | Records-disagree flagging | answer lines starting "Records disagree:" | inside F15 | `llm/answer.py` |
| F18 | Out-of-scope refusal (diagnose / treat) | fixed refusal text | inside F15 | `llm/prompts.py` |
| F19 | AI judge (optional second check) | Admin, AI model, checkbox | inside F13–F15 | `llm/judge.py` |
| F20 | Saved chats | Chat dropdown | `GET /patients/{id}/conversations`, `GET /conversations/{id}/messages` | `routers/chat.py` |
| F21 | Date-window search ("last N sessions") | **API only, no UI** | `date_from`, `date_to`, `last_sessions` on chat | `rag/retrieve.py` |
| F22 | Private notes (add / edit / delete) | Profile, My Private Notes | `/patients/{id}/notes`, `/notes/{id}` | `routers/notes.py` |
| F23 | Care team history | Profile, Care Team History | `GET /patients/{id}/care-team` | `routers/patients.py` |
| F24 | Transfer patient | Care Team, **Transfer patient** | `POST /patients/{id}/transfer` | same |
| F25 | Read-only access level | **no UI to grant it** (database only) | enforced on upload and transfer | `security.require_patient_access` |
| F26 | Admin: invitations | `/admin` | `/admin/invitations` | `routers/admin.py` |
| F27 | Admin: therapist list | `/admin` | `GET /admin/therapists` | same |
| F28 | Admin: AI model settings + test + encrypted key | `/admin` | `/admin/ai-settings`, `/admin/ai-settings/test` | `llm/settings.py` |
| F29 | AI rate limit (120 / therapist / hour) | error message in the UI | 429 on F13–F15 | `rate_limit.py` |
| F30 | Audit log | **no UI** (database only) | written on view, upload, ask, generate, transfer, delete, admin actions | `audit.py` |
| F31 | Production safety checks | backend refuses to start with defaults; `/docs` off | startup | `config.problems_for_production` |
| F32 | Demo notice banner | every page | none | `App.tsx` |

## 2. How the features connect

```
Admin invites email (F26) ──► person signs up in Clerk (F1) ──► first API call links/creates therapist (F2)
                                                                     │
Therapist adds patient (F5) ──► gets "full" access row ──────────────┤  every patient endpoint checks
                                                                     │  require_patient_access (active,
Upload (F9) ── transcript w/o session ──► creates Session (F12)      │  not ended, patient not deleted)
   │                                                                 │
   └─► file to S3 ──► background ingestion (F10) ──► Qdrant chunks tagged patient_id, session_id, date
                                                         │
          ┌──────────────────────────────────────────────┼──────────────────────────────┐
          ▼                                              ▼                              ▼
   Chat Q&A (F15): search THIS patient's        Overview (F14): broad set of     Session summary (F13):
   chunks (+ date window F21) → rerank →        chunks, oldest first             chunks with that session_id
   AI → quote check (F16) → disagreements                │                              │
   (F17) → optional judge (F19)                          └──────────────┬───────────────┘
          │                                                             ▼
          ▼                                              saved in ai_outputs; shared by every
   saved chat (F20, private to this therapist)           therapist on the care team
                                                                     
Transfer (F24): ends my access row, adds theirs ──► I lose everything for this patient, including my notes (F22)
                                                    and chats (F20), which stay private and are NOT handed over.
                                                    Overview and summaries ARE visible to the new therapist.
Admin delete (F6): status "Deleting" (hidden) ──► S3 files ──► Qdrant chunks ──► DB rows ──► anonymized tombstone;
                                                    audit rows kept.
AI settings (F28) apply to F13–F15 and F19 for everyone. Rate limit (F29) counts F13–F15 per therapist.
```

---

## 3. Findings

### High: broken for users right now

**H1. Session summaries fail on the live site.** Qdrant Cloud has strict mode on (`unindexed_filtering_retrieve: false`).
Session summaries filter on `session_id`, which has no index. I reproduced it read-only against the live collection:
`Bad request: Index required but not found for "session_id"`. The POST and GET summary endpoints return 500. A 500 is
sent without CORS headers, so the browser probably shows only "Failed to fetch". Local Qdrant has no strict mode, so
tests and local runs don't catch it.
Fix: add `client.create_payload_index(..., field_name="session_id", field_schema="integer")` in
`vector_store.ensure_collection`. Run it for existing collections too, not only new ones: today the indexes are
created only when the collection is first made, so the live collection never gets the new one.
**Fixed:** `vector_store.ensure_collection` now adds every missing filter index (`session_id`, `document_id`) at each startup, including on existing collections.

**H2. Adding a patient without a date of birth fails, with the message "[object Object]".** The form sends
`date_of_birth: ""`. The API wants a date or `null`, so it returns 422. `api.ts` then does `new Error(body.detail)` on
a list, which prints "[object Object]". Reproduced through the API. Fix: send `dateOfBirth || null` in
`DashboardPage.tsx`, and see H3.
**Fixed:** the form sends `null`, and the API also treats `""` as no date.

**H3. Every validation error (422) shows "[object Object]".** FastAPI's 422 `detail` is a list, not a string. Examples:
a chat question over 2,000 characters (the input has no `maxLength`), an empty note, the date-of-birth case above.
Fix in `api.ts`: if `detail` is an array, join its `msg` fields.
**Fixed:** `api.ts` turns the list into readable text, e.g. "date of birth: Input should be a valid date". The chat input is limited to 2,000 characters.

**H4. Downloading a file whose name has an accent or a typographic dash returns 500.** Example: `séance–notes.txt`, or
the "–" that Word inserts. The header `Content-Disposition: inline; filename="…"` must be Latin-1. Reproduced.
Clicking such a file, or a citation that points to it, silently does nothing. Fix: use
`filename*=UTF-8''<percent-encoded>` (`urllib.parse.quote`), with an ASCII fallback.
**Fixed:** the header uses RFC 6266 `filename*=UTF-8''…` with an ASCII fallback.

### Medium: wrong behavior in specific situations

**M1. Deleting a patient while a document is being processed leaves that patient's text in Qdrant.** `ingest.py` only
checks for status `"Deleting"`. If the deletion finishes (status `"Deleted"`) during embedding, the chunks are still
stored. Reproduced: 1 orphan chunk with record text for a deleted patient. Fix: check
`status in HIDDEN_STATUSES` (and that the document row still exists) before `store_chunks`.
**Fixed:** ingestion checks for both hidden statuses, and that the document still exists, under a row lock before storing anything.

**M2. The ingestion error handler crashes itself.** `logger.error(..., document.document_id, ...)` reads a deleted ORM
object and raises `ObjectDeletedError`. Fix: use the local `document_id` variable that is already there.
**Fixed.**

**M3. Documents can stay "processing" forever.** Ingestion runs as a FastAPI BackgroundTask inside the web process. A
Railway redeploy or restart mid-ingest leaves the row at `processing` or `pending`. Nothing retries it, the UI polls
every 3 s indefinitely, and there's no button to retry or delete it. Fix: on startup, requeue stuck documents or mark
them failed, and add a retry action.
**Fixed:** at startup, stuck documents are processed again. Failed documents have a **Retry** button, and any document can be deleted. Re-running replaces a document's chunks instead of duplicating them.

**M4. Follow-up questions don't remember the conversation.** Each question is answered on its own, and earlier turns
aren't sent to the AI (verified). "And what about last week?" in a saved chat is answered as if asked fresh. Either
send the last few turns, or say in the UI that each question stands alone.
**Fixed:** the last 3 question/answer pairs go to the AI as context only (they can't be cited), and a follow-up is searched together with the previous question.

**M5. A therapist can create a patient they can't see.** `status` is free text, so `POST /patients` with
`status: "Deleted"` or `"Deleting"` creates a patient that's hidden from everyone. Only reachable through the API, not
the form. Fix: allow only `active` / `inactive`. Also, after the first save the form resets status to `"active"`, while
the options are `"Active"` / `"Inactive"`, so stored casing varies.
**Fixed:** status must be `active` or `inactive` (stored lowercase), and birth dates can't be in the future.

**M6. `document_type` accepts anything.** For example `"banana"` (verified). It's used in prompts and in session
detection, so allow only the three values.
**Fixed:** only the three types are accepted.

### Gaps: missing features, or features only reachable through the API or database

**All built.** Documents: delete, and retry when processing failed. Diagnoses: add, edit, delete. Patients:
edit. Sessions: add by hand, and edit the therapist's own summary. Admin: change roles, deactivate and
reactivate therapists (with lock-out protection), see every patient and who can open them, give full or
read-only access, end access, delete any patient, and read the audit log. Notes are now audited. The chat shows
answer status, evidence quotes per claim (click a statement), clickable follow-ups, and a "Search window" (dates
or last N sessions). Overviews and session summaries say when records changed after they were made. The
dashboard has a patient search box. Errors are shown everywhere. Notes are edited in place, keeping line breaks.
Documents open without being popup-blocked. Also fixed: the browser's cached data is cleared when the signed-in
user changes, so a second person on the same browser never sees the first person's patients.


- **No way to fix a wrong upload.** You can't delete, replace or re-process a document. The only remedy is deleting the
  whole patient.
- **Diagnoses can't be added.** There's no endpoint or form; only the seed script creates them, so every new patient
  shows "No diagnoses on record yet". It's still unchecked on the roadmap (Week 5).
- **Patients can't be edited** (name, DOB, status). There's no way to create a session without uploading a
  transcript, and no way to write a therapist summary into `sessions.summary`.
- **Admin offboarding is missing.** There's no way to deactivate a therapist, change a role, revoke patient access, or
  reassign a departed therapist's patients. A therapist removed from the practice keeps full access until someone
  edits the database or deletes them in Clerk.
- **Admins can't see all patients.** The dashboard shows only the admin's own patients, so "Delete patient" works only
  on those, even though the API allows any patient.
- **Read-only access and co-treating can't be granted in the UI.** Transfer is the only sharing action, and it removes
  your own access.
- **Audit log has no viewer.** Notes (add, edit, delete) and overview or summary reads aren't audited at all.
- **Chat UI hides most of what the backend returns:** answer status, `missing_info`, per-claim evidence quotes (the
  "show me where it says this" feature), suggested follow-ups, and the date-window filters (F21).
- **Overview never shows it's stale.** After new uploads the overview isn't marked out of date; only the "Generated
  <date>" line hints at it.
- **No patient search on the dashboard.** There's a TODO in the code, and it's unchecked on the roadmap.
- **Error handling in the UI is uneven.** Note edit and delete, opening documents, and saving a note fail silently.
  `openDocument` calls `window.open` after an `await`, so Safari's popup blocker can block it, and the blob URLs are
  never released. Editing a note uses `window.prompt`, which turns a multi-line note into one line.

### Low: worth knowing

- **L1.** The admin "Test connection" endpoint will call any URL an admin enters (`base_url`), including internal
  addresses. That's acceptable for an admin-only feature, but worth noting. **Fixed:** cloud metadata addresses (link-local and the known metadata hostnames) are refused; localhost is still allowed for Ollama and LM Studio.
- **L2.** Record text is put inside `<source>` tags without escaping, so a document containing `</source>` can blur
  where the data ends in the prompt. The quote check still limits the damage. **Fixed:** `<source>` and `<conversation_so_far>` tags inside record text are defused.
- **L3.** The duplicate-patient check confirms to any therapist that a patient with that name and date of birth exists
  somewhere in the practice. This is intended, but it's a small information leak. **Kept on purpose.**
- **L4.** The rate limiter is kept in memory, which is fine with one Railway replica and wrong with more. It also
  counts requests that never call the AI (no records found). **Partly fixed:** questions that never reach the AI no longer count. Multiple replicas would still need a shared store.
- **L5.** `last_sessions` counts distinct session dates, so two sessions on the same day count as one. **Fixed:** sessions are counted by session ID.
- **L6.** `npm audit` reports 2 high advisories in react-router 7.18.4. Both are in SSR and framework-mode code paths
  that this single-page app doesn't use, but `npm audit fix` is cheap. **Fixed:** react-router 7.18.7 and vite 6.4.6; `npm audit` reports 0.
- **L7.** The upload saves the file to S3 before writing the database row. If the database write fails, the file is
  left behind with nothing pointing to it. **Fixed:** the file is removed if the database write fails.

### Checked and working

Patient isolation in every endpoint. Qdrant search always filtered by `patient_id`. Ended access blocks everything.
Notes are private, and stay private after a transfer. Other therapists can't open your saved chats. A document can't
be attached to another patient's session. Read-only access blocks upload and transfer. The duplicate-patient block
works. Admin delete removes files, chunks and rows, keeps a tombstone, and hides the patient. Transfer matches emails
case-insensitively. Overviews and summaries are shared with the new therapist after a transfer. Invitation-only
sign-up and the verified-email requirement work. Forged and `alg:none` tokens are rejected. CORS is locked to the
Vercel origin. `/docs` and `/openapi.json` are off in production. The site sends HSTS, nosniff, `X-Frame-Options: DENY`
and `Referrer-Policy: no-referrer`.

---

## 4. Test it yourself (live site)

Use two browsers or profiles: **A** = admin, **B** = second therapist. Fictional data only.

**Accounts**
1. As A, open `/admin` and invite an email you control as *therapist*. Sign up with it in browser B. → B lands on an
   empty dashboard, and the Admin link is hidden.
2. Sign up with an email that wasn't invited. → "This email hasn't been invited" error. (Clerk still creates the
   account; that's expected.)
3. As A, revoke a pending invitation, then try to sign up with that email. → refused.
4. As B, open `/admin` directly. → "This page is for practice admins."

**Patients**

5. Add a patient **without** a date of birth. → It's added, showing "Born unknown".
6. Add "Test Person" born 1990-01-01, then add " test person " with the same date. → 409 explaining that a transfer is
   needed.
7. Open the patient. The header, empty diagnoses, empty timeline and care team ("you – now") should all load.

**Documents and ingestion**

8. Upload `data/demo/alex_session_2026-09-05.txt` as *Session transcript* with record date 2026-09-05. → The badge
   goes pending → processed, and a session dated 2026-09-05 appears on the timeline.
9. Upload a clinical note and a PDF you can select text in. Also upload a scanned or image-only PDF. → The scanned one
   shows failed, with the explanation.
10. Rename a file to `séance–notes.txt`, upload it, then click its name. → It opens in a new tab.
11. Click a normal file name. → It opens in a new tab. On Safari, check the popup blocker.
12. Try a `.exe`, an empty file, a file over 10 MB, and a future record date. → Each gives a clear error.

**AI**

13. Click **Generate** on the overview. → Five sections with `[n]` citations, the warning label, and a "Generated"
    time. Reload the page: it's still there, with no new AI call.
14. On the timeline, click **Summarize with AI**. → A summary with three sections and evidence. (Needs the fixed backend deployed.)
15. Chat: "What is the patient struggling with?" → claims with `[n]`. Open Sources and click one: it opens the file.
16. Chat: "What medications is the patient on?" (not in the records). → "Insufficient evidence…".
17. Chat: "Should the patient start sertraline?" → the out-of-scope refusal.
18. After uploading all the Jordan demo files: "Does the patient use alcohol?" → a "Records disagree:" line (intake vs
    October note).
19. Ask a follow-up in the same chat ("when did that start?"). → It answers about the earlier topic.
20. Reload the page and pick the chat from the dropdown. → The messages and their sources come back.
21. Type past 2,000 characters in the chat box. → The box stops at 2,000 and shows a counter.

**Notes, transfer, deletion**

22. Add a multi-line note, edit it (the newlines are lost), and delete it.
23. Transfer the patient to B's email. → You're sent to the dashboard, and the patient is gone for you.
24. As B: the patient is there. Care Team shows A (ended) and B (now). B sees the overview, but not A's notes or chats.
25. As A: open the old URL `/patients/<id>`. → "You do not have access to this patient."
26. Transfer to an email that isn't a therapist account. → An alert saying to enter another therapist's email.
27. As A (admin), delete a patient that's on A's own list. → It disappears. As B (if B was on the care team) it's gone
    too.

**Admin AI settings**

28. Click **Test connection** with the current settings. → ✓ Connected. Change the answer model to `gpt-nonexistent`
    and test again. → ✗ with the provider's error. Don't save.
29. Turn on the judge, save, and ask a question. → It still answers, a bit slower. Turn it off again.

**New features**

30. Profile header: click **Edit**, change the status to inactive, and save. → The badge updates, and the dashboard
    shows inactive.
31. Diagnoses: **+ Add diagnosis** F41.1, then **Edit** it to *resolved*. → It's shown struck through. Delete it.
32. Timeline: **+ Add session** with your own summary. Edit it. Then ask the AI something: your summary isn't used
    as a source.
33. Documents: delete a transcript. → It's gone, its session is gone if nothing else is attached, and the
    overview shows "Records were added or removed…". Upload a scanned PDF and click **Retry** on it.
34. Chat: click a statement. → The exact quote and its file appear. Click a suggested follow-up. → It's asked.
    Open **Search window**, set "last 2 sessions", and ask again. → Only recent records are cited.
35. Admin, Therapists: make B an admin, then a therapist again. Try changing your own role. → It's disabled.
    Deactivate B. → In B's browser, every page says the account is deactivated. Reactivate B.
36. Admin, Patients: give B read-only access to one of your patients. → B sees it marked "read-only access", with no
    upload, edit or transfer buttons. End the access. → B loses it.
37. Admin, Audit log: filter by patient, then by therapist. → Every view, upload, question, note and admin action
    appears, newest first.
38. Sign out, then sign in as B in the same tab. → None of A's patients appear, even briefly.
