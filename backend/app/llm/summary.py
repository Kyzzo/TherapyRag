"""
AI summaries, shown with the "AI-generated" warning label:
  - generate_patient_overview: the sectioned overview on the profile page (all of the patient's records)
  - generate_session_summary:  a short sectioned summary of ONE session

Both work like answers (see answer.py): the AI returns JSON claims with source numbers, and
the code removes any claim that doesn't cite a real source before anything is shown.
Which chunks to send is decided by app/rag/retrieve.py (get_overview_chunks, get_session_chunks).
"""

from pydantic import BaseModel, Field

from app.llm.citations import Claim, ask_for_json, keep_cited_claims
from app.llm.prompts import (
    INSUFFICIENT_EVIDENCE,
    OVERVIEW_SECTIONS,
    OVERVIEW_SYSTEM_PROMPT,
    SESSION_SECTIONS,
    SESSION_SUMMARY_SYSTEM_PROMPT,
    format_sources,
)


class SummaryReply(BaseModel):
    """What we ask the AI to send back: {"sections": {"background": [claims], ...}}."""

    sections: dict[str, list[Claim]]


class Section(BaseModel):
    key: str
    title: str
    claims: list[Claim] = Field(default_factory=list)  # empty = no evidence in the records


class Summary(BaseModel):
    sections: list[Section]
    removed_claims: int = 0  # claims the source attribution check threw out

    @property
    def text(self) -> str:
        """Plain-text version for screens that show one block of text."""
        blocks = []
        for section in self.sections:
            body = "\n".join(f"- {claim.render()}" for claim in section.claims) or INSUFFICIENT_EVIDENCE
            blocks.append(f"{section.title}\n{body}")
        return "\n\n".join(blocks)


def generate_patient_overview(chunks: list[dict]) -> Summary:
    return _summarize(chunks, OVERVIEW_SYSTEM_PROMPT, OVERVIEW_SECTIONS, "Write the patient overview.")


def generate_session_summary(chunks: list[dict]) -> Summary:
    return _summarize(chunks, SESSION_SUMMARY_SYSTEM_PROMPT, SESSION_SECTIONS, "Summarize this session.")


def _summarize(chunks: list[dict], system_prompt: str, sections: dict[str, tuple[str, str]], task: str) -> Summary:
    # No records? Every section is empty, and we don't call the AI.
    if not chunks:
        return Summary(sections=[Section(key=key, title=title) for key, (title, _) in sections.items()])

    # Don't re-sort here: source [1] must be chunks[0], the same numbering the router sends to the
    # frontend. The retrieve.py functions already return chunks oldest first.
    user_message = f"Patient records:\n\n{format_sources(chunks)}\n\n{task}"
    reply = ask_for_json(system_prompt, user_message, SummaryReply)

    # Build the sections in OUR order. Unknown keys from the AI are ignored; missing ones are empty.
    result, removed = [], 0
    for key, (title, _) in sections.items():
        kept, dropped = keep_cited_claims(reply.sections.get(key, []), source_count=len(chunks))
        result.append(Section(key=key, title=title, claims=kept))
        removed += dropped
    return Summary(sections=result, removed_claims=removed)
