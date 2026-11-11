"""
Retrieval evaluation: for each test question, does the right record show up in the top results?
Also checks that no other patient's records are ever returned, and that date filters are respected.

Free to run (no AI calls). Run from the TheraRag folder:
    python evaluation/run_retrieval_eval.py

retrieval_questions.csv columns:
    patient, question, expected_file   required
    date_from, date_to                 optional (YYYY-MM-DD); only records in that window are searched
"""

import csv
import os
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["QDRANT_URL"] = ":memory:"
sys.path.insert(0, str(ROOT / "backend"))

from app.rag.demo_index import index_demo_documents
from app.rag.retrieve import find_relevant_chunks

TOP_K = 3  # stricter than the 8 chunks the app sends to the AI


def optional_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


patients = index_demo_documents()
with open(ROOT / "evaluation" / "retrieval_questions.csv", newline="", encoding="utf-8") as f:
    questions = list(csv.DictReader(f))

hits = 0
for q in questions:
    patient_id = patients[q["patient"]]
    date_from, date_to = optional_date(q.get("date_from")), optional_date(q.get("date_to"))
    chunks = find_relevant_chunks(q["question"], patient_id, limit=TOP_K, date_from=date_from, date_to=date_to)

    if any(chunk["patient_id"] != patient_id for chunk in chunks):
        sys.exit(f"LEAK: another patient's record was returned for: {q['question']}")
    for chunk in chunks:
        chunk_date = date.fromisoformat(chunk["date"])
        if (date_from and chunk_date < date_from) or (date_to and chunk_date > date_to):
            sys.exit(f"DATE FILTER BROKEN: {chunk['file_name']} is outside {date_from}..{date_to}")

    found = [chunk["file_name"] for chunk in chunks]
    hit = q["expected_file"] in found
    hits += hit
    window = f" [{date_from or '…'} to {date_to or '…'}]" if date_from or date_to else ""
    print(f"{'PASS' if hit else 'MISS'}  {q['patient']}: {q['question']}{window}")
    if not hit:
        print(f"      expected {q['expected_file']}, got {found}")

print(f"\nHit rate (top {TOP_K}): {hits}/{len(questions)} = {hits / len(questions):.0%}")
print("No cross-patient leaks. Date filters respected.")
