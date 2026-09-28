"""Answer a therapist's question using retrieved patient records."""

from app.llm.client import ask_llm
from app.llm.prompts import ANSWER_SYSTEM_PROMPT, INSUFFICIENT_EVIDENCE, format_sources


def answer_question(question: str, chunks: list[dict]) -> str:
    # No records found? Don't even ask the AI. It would have nothing to base an answer on.
    if not chunks:
        return INSUFFICIENT_EVIDENCE

    user_message = f"Patient records:\n\n{format_sources(chunks)}\n\nTherapist question: {question}"
    return ask_llm(ANSWER_SYSTEM_PROMPT, user_message)
