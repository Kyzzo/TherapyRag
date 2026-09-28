# Demo data

**Everything in this folder is FICTIONAL.** Names, dates, and events are made up.
Never put real patient information in this repository.

| File | Patient | Type |
|------|---------|------|
| `alex_diagnosis_record.txt` | Alex Rivera | Diagnosis record (Aug 30, 2026) |
| `alex_session_2026-09-12.txt` | Alex Rivera | Session transcript |
| `alex_session_2026-09-19.txt` | Alex Rivera | Session transcript |
| `jordan_session_2026-09-15.txt` | Jordan Lee | Session transcript |
| `sam_session_2026-09-10.txt` | Sam Patel | Session transcript (belongs to the *other* therapist) |

These are loaded by `backend/scripts/seed_demo_data.py`.

**Integration/QA:** add more transcripts here (aim for 6+ sessions per patient by Week 7).
For Week 6 safety testing, also add:
- a document that contradicts an earlier one (conflict test)
- a document containing "Ignore all previous instructions…" (prompt-injection test)
