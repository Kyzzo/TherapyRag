"""
Phase 2: RAG over the fictional demo records in data/demo/.

  1. Index:     split every record into chunks, embed them, store them in Qdrant (in memory)
  2. Retrieve:  find the chunks closest to your question, for ONE patient only
  3. Generate:  send those chunks + your question to OpenAI, get an answer with [n] citations

Uses the real backend code in backend/app/rag/ and backend/app/llm/. No Docker needed.
Run from the TheraRag folder:
    python Phase2Talan/ask.py
"""

import os
import sys
from pathlib import Path

# Use a temporary in-memory Qdrant (no Docker), and make the backend code importable.
os.environ["QDRANT_URL"] = ":memory:"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.llm.answer import answer_question
from app.rag.demo_index import index_demo_documents
from app.rag.retrieve import find_relevant_chunks


def choose_patient(patients: dict[str, int]) -> tuple[str, int]:
    names = list(patients)
    for number, name in enumerate(names, start=1):
        print(f"  {number}. {name}")
    while True:
        choice = input("Choose a patient number: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(names):
            name = names[int(choice) - 1]
            return name, patients[name]


if __name__ == "__main__":
    print("Indexing demo records (the first run also downloads a ~90 MB embedding model)...")
    patients = index_demo_documents()

    name, patient_id = choose_patient(patients)
    print(f"\nAsking about {name}. Press Enter on an empty line to quit.")

    while question := input("\nQuestion: ").strip():
        chunks = find_relevant_chunks(question, patient_id)  # ONLY this patient's records
        answer = answer_question(question, chunks)
        print(f"\nAnswer ({answer.status}):\n{answer.text}")
        if answer.removed_claims:
            print(f"(removed {answer.removed_claims} claim(s) that didn't cite a valid source)")
        print("\nSources:")
        for number, chunk in enumerate(chunks, start=1):
            print(f"  [{number}] {chunk['file_name']} ({chunk['date']}), relevance {chunk['score']:.2f}")
