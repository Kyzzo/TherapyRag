"""
Phase 1: read a text file and ask an AI questions about it.

This is the simplest possible version of RAG:
  1. Read the file            (later: search a database for the right pieces)
  2. Put it in the prompt     ("context")
  3. Ask the AI a question    -> it answers using only that text

Run from the TheraRag folder:
    python Phase1Talan/ask.py
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # loads OPENAI_API_KEY (and optionally OPENAI_MODEL) from the .env file

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# Step 1: Read the file
notes = Path(__file__).parent.joinpath("patient_notes.txt").read_text(encoding="utf-8")

# Step 2: The rules for the AI
SYSTEM_PROMPT = (
    "You are an assistant for therapists reviewing patient records. "
    "Answer ONLY using the notes provided. If the notes don't contain the answer, "
    'say "Insufficient evidence in the available records." Do not make diagnoses.'
)

client = OpenAI()  # reads OPENAI_API_KEY automatically


def ask(question: str) -> str:
    # Step 3: Send the notes + question to the AI
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Notes:\n{notes}\n\nQuestion: {question}"},
        ],
    )
    return response.choices[0].message.content


if __name__ == "__main__":
    print("Ask a question about the notes (press Enter on an empty line to quit).")
    while True:
        question = input("\nQuestion: ").strip()
        if not question:
            break
        print("\nAnswer:", ask(question))
