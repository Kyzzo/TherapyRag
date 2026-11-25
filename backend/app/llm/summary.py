"""
AI summaries, shown with the "AI-generated" warning label:
  - generate_patient_overview: the sectioned overview on the profile page (all of the patient's records)
  - generate_session_summary:  a short sectioned summary of ONE session

Both work like answers (see answer.py): the AI returns JSON claims with evidence (source number + exact
quote), and the code removes any claim whose citations can't be verified before anything is shown.
Which chunks to send is decided by app/rag/retrieve.py (get_overview_chunks, get_session_chunks).
"""

from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.llm.citations import Claim, ask_for_json, keep_cited_claims
from app.llm.judge import ClaimVerdict, apply_judge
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
from app.llm.settings import LLMSettings, env_settings


class SummaryReply(BaseModel):
    """
    What we ask the AI to send back: {"sections": {"background": [claims], ...}}.
    Claims are checked one by one later (parse_claims), so one malformed claim (seen live: a claim
    with no "text") drops only that claim instead of throwing away the whole summary.
    """

    sections: dict[str, list[Any]]


def parse_claims(raw_claims: list[Any]) -> tuple[list[Claim], int]:
    """Valid claims, and how many were malformed (dropped)."""
    claims, malformed = [], 0
    for raw in raw_claims:
        try:
            claims.append(Claim.model_validate(raw))
        except ValidationError:
            malformed += 1
    return claims, malformed


class Section(BaseModel):
    key: str
    title: str
    claims: list[Claim] = Field(default_factory=list)  # empty = no evidence in the records


class Summary(BaseModel):
    sections: list[Section]
    removed_claims: int = 0  # claims the source attribution check threw out
    prompt_version: str
    model: str | None = None  # None = no AI call was made (no records)
    # Citation judge (only when live judging is on in AI settings):
    judged: bool = False
    judge_verdicts: list[ClaimVerdict] = Field(default_factory=list)  # one per claim BEFORE removal, all sections in order
    removed_by_judge: int = 0

    @property
    def text(self) -> str:
        """Plain-text version for screens that show one block of text."""
        blocks = []
        for section in self.sections:
            body = "\n".join(f"- {claim.render()}" for claim in section.claims) or INSUFFICIENT_EVIDENCE
            blocks.append(f"{section.title}\n{body}")
        return "\n\n".join(blocks)


def generate_patient_overview(chunks: list[dict], llm: LLMSettings | None = None) -> Summary:
    return _summarize(
        chunks, OVERVIEW_SYSTEM_PROMPT, OVERVIEW_PROMPT_VERSION, OVERVIEW_SECTIONS, "Write the patient overview.", llm
    )


def generate_session_summary(chunks: list[dict], llm: LLMSettings | None = None) -> Summary:
    return _summarize(
        chunks, SESSION_SUMMARY_SYSTEM_PROMPT, SESSION_SUMMARY_PROMPT_VERSION, SESSION_SECTIONS, "Summarize this session.", llm
    )


def _summarize(
    chunks: list[dict],
    system_prompt: str,
    version: str,
    sections: dict[str, tuple[str, str]],
    task: str,
    llm: LLMSettings | None,
) -> Summary:
    # No records? Every section is empty, and we don't call the AI.
    if not chunks:
        empty = [Section(key=key, title=title) for key, (title, _) in sections.items()]
        return Summary(sections=empty, prompt_version=version)

    # Don't re-sort here: source [1] must be chunks[0], the same numbering the router sends to the
    # frontend. The retrieve.py functions already return chunks oldest first.
    llm = llm or env_settings()
    user_message = f"Patient records:\n\n{format_sources(chunks)}\n\n{task}"
    reply = ask_for_json(system_prompt, user_message, SummaryReply, llm=llm, purpose="summary")

    # Build the sections in OUR order. Unknown keys from the AI are ignored; missing ones are empty.
    result, removed = [], 0
    for key, (title, _) in sections.items():
        claims, malformed = parse_claims(reply.sections.get(key, []))
        kept, dropped = keep_cited_claims(claims, chunks)
        result.append(Section(key=key, title=title, claims=kept))
        removed += dropped + malformed
    summary = Summary(sections=result, removed_claims=removed, prompt_version=version, model=llm.summary_model)

    all_claims = [claim for section in result for claim in section.claims]
    if llm.judge_live and all_claims:
        # One judge call for every claim in every section, then put the survivors back in their sections.
        kept, verdicts, judged = apply_judge(all_claims, chunks, llm)
        kept_ids = {id(claim) for claim in kept}
        for section in result:
            section.claims = [claim for claim in section.claims if id(claim) in kept_ids]
        summary.judged, summary.judge_verdicts = judged, verdicts
        summary.removed_by_judge = len(all_claims) - len(kept)
    return summary
