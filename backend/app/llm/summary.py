"""
AI summaries, shown with the "AI-generated" warning label:
  - generate_patient_overview: the sectioned overview on the profile page (all of the patient's records)
  - generate_session_summary:  a short sectioned summary of ONE session

Both work like answers (see answer.py): the AI returns JSON claims with evidence (source number + exact
quote), and the code removes any claim whose citations can't be verified before anything is shown.
Which chunks to send is decided by app/rag/retrieve.py (get_overview_chunks, get_session_chunks).
"""

from pydantic import BaseModel, Field

from app import config
from app.llm.citations import Claim, ask_for_json, keep_cited_claims
from app.llm.prompts import (
    INSUFFICIENT_EVIDENCE,
    OVERVIEW_PROMPT_VERSION,
    OVERVIEW_SECTIONS,
    OVERVIEW_SYSTEM_PROMPT,
    SESSION_SECTIONS,
    SESSION_SUMMARY_PROMPT_VERSION,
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
    prompt_version: str
    model: str | None = None  # None = no AI call was made (no records)

    @property
    def text(self) -> str:
        """Plain-text version for screens that show one block of text."""
        blocks = []
        for section in self.sections:
            body = "\n".join(f"- {claim.render()}" for claim in section.claims) or INSUFFICIENT_EVIDENCE
            blocks.append(f"{section.title}\n{body}")
        return "\n\n".join(blocks)


def generate_patient_overview(chunks: list[dict]) -> Summary:
    return _summarize(
        chunks, OVERVIEW_SYSTEM_PROMPT, OVERVIEW_PROMPT_VERSION, OVERVIEW_SECTIONS, "Write the patient overview."
    )


def generate_session_summary(chunks: list[dict]) -> Summary:
    return _summarize(
        chunks, SESSION_SUMMARY_SYSTEM_PROMPT, SESSION_SUMMARY_PROMPT_VERSION, SESSION_SECTIONS, "Summarize this session."
    )


def _summarize(
    chunks: list[dict], system_prompt: str, version: str, sections: dict[str, tuple[str, str]], task: str
) -> Summary:
    # No records? Every section is empty, and we don't call the AI.
    if not chunks:
        empty = [Section(key=key, title=title) for key, (title, _) in sections.items()]
        return Summary(sections=empty, prompt_version=version)

    # Don't re-sort here: source [1] must be chunks[0], the same numbering the router sends to the
    # frontend. The retrieve.py functions already return chunks oldest first.
    user_message = f"Patient records:\n\n{format_sources(chunks)}\n\n{task}"
    reply = ask_for_json(system_prompt, user_message, SummaryReply, model=config.OPENAI_MODEL)

    # Build the sections in OUR order. Unknown keys from the AI are ignored; missing ones are empty.
    result, removed = [], 0
    for key, (title, _) in sections.items():
        kept, dropped = keep_cited_claims(reply.sections.get(key, []), chunks)
        result.append(Section(key=key, title=title, claims=kept))
        removed += dropped
    return Summary(sections=result, removed_claims=removed, prompt_version=version, model=config.OPENAI_MODEL)
