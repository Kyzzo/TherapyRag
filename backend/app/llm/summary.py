"""Write the AI-generated patient overview shown on the profile page."""

from app.llm.client import ask_llm
from app.llm.prompts import INSUFFICIENT_EVIDENCE, SUMMARY_SYSTEM_PROMPT, format_sources

# The search query used to collect a broad picture of the patient.
OVERVIEW_SEARCH_QUERY = "background, recurring themes, stressors, diagnoses, treatment goals, important life events"


def generate_patient_overview(chunks: list[dict]) -> str:
    if not chunks:
        return INSUFFICIENT_EVIDENCE

    # Oldest first, so the AI reads the history in order.
    chunks = sorted(chunks, key=lambda chunk: chunk["date"])
    user_message = f"Patient records:\n\n{format_sources(chunks)}\n\nWrite the patient overview."
    return ask_llm(SUMMARY_SYSTEM_PROMPT, user_message)
