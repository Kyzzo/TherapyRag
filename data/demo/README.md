# Demo dataset

**SYNTHETIC DATA ONLY. Never put real patient information here.**

**Owner:** QA (Joseph). Spec in DESIGN.md section 12.

Target: ~6 fictional patients across 2 therapists, 6–15 sessions each, as PDF/DOCX/TXT. Must include:

- a patient who **transfers** between therapists
- a diagnosis that is updated or contradicted over time
- a patient with almost no records (for insufficient-evidence demos)
- a document containing an embedded prompt-injection string
- a distinctive **canary fact** per patient, used by the isolation tests

Suggested layout: `data/demo/<patient-slug>/<yyyy-mm-dd>_<doc-type>.<ext>`.
