# Phase 1: Ask an AI about a text file

Proves we can send a document to an LLM and get answers based on it. No databases or website.

| File | Purpose |
|------|---------|
| `patient_notes.txt` | Short fictional note |
| `ask.py` | Sends the note + your question to OpenAI, prints the answer |

## Run

Setup: steps 1–4 in [docs/SETUP.md](../docs/SETUP.md). Then, from the project folder:

```bash
source backend/.venv/Scripts/activate
python Phase1Talan/ask.py
```

## Test questions

| Question | Expected |
|----------|----------|
| Why has Alex had trouble sleeping? | Work deadline |
| Who did Alex argue with? | Sister, about missed dinners |
| What medication is Alex taking? | "Insufficient evidence in the available records." |

The last one is the key test: the AI must not make things up.

## Next phases

Pasting the whole file works for 3 sentences, not hundreds of transcripts. The full project splits documents into chunks, stores them in Qdrant, and sends only the most relevant chunks to the AI (see [docs/HOW_IT_WORKS.md](../docs/HOW_IT_WORKS.md)).
