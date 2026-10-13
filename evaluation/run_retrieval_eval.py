"""
Retrieval evaluation: for each test question, does the right record show up in the top results?
Also checks that no other patient's records are ever returned.

Free to run (no AI calls). Run from the TheraRag folder:
    python evaluation/run_retrieval_eval.py
"""

import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["QDRANT_URL"] = ":memory:"
sys.path.insert(0, str(ROOT / "backend"))

from app.rag.demo_index import index_demo_documents
from app.rag.retrieve import find_relevant_chunks

TOP_K = 3  # stricter than the 8 chunks the app sends to the AI

patients = index_demo_documents()
with open(ROOT / "evaluation" / "retrieval_questions.csv", newline="", encoding="utf-8") as f:
    questions = list(csv.DictReader(f))

hits = 0
for q in questions:
    patient_id = patients[q["patient"]]
    chunks = find_relevant_chunks(q["question"], patient_id, limit=TOP_K)

    if any(chunk["patient_id"] != patient_id for chunk in chunks):
        sys.exit(f"LEAK: another patient's record was returned for: {q['question']}")

    found = [chunk["file_name"] for chunk in chunks]
    hit = q["expected_file"] in found
    hits += hit
    print(f"{'PASS' if hit else 'MISS'}  {q['patient']}: {q['question']}")
    if not hit:
        print(f"      expected {q['expected_file']}, got {found}")

print(f"\nHit rate (top {TOP_K}): {hits}/{len(questions)} = {hits / len(questions):.0%}")
print("No cross-patient leaks.")
