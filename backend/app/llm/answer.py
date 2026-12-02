"""Answer a therapist's question using retrieved patient records.

Flow:
  1. No chunks? Insufficient evidence, and we don't call the AI at all.
  2. Ask the AI for a JSON answer: a list of claims, each with evidence (source number + exact quote).
  3. Check the JSON has the right shape. If it doesn't, ask once more, then give up with an error.
  4. Source attribution check (done in code, not trusted to the prompt):
       - every cited number must be one of the sources we actually sent (1..number of chunks)
       - its quote must really appear in that source's text
       - a claim with no verified citation is removed
     If no claims survive, the answer becomes insufficient evidence.
  5. Disagreements between records (a separate list in the reply) get the same check, must quote at least
     two different records, and are shown first as claims labelled "Records disagree:" by code.
  6. Build the text the therapist sees ONLY from the claims that passed the check.
"""

import re
from enum import StrEnum

from pydantic import BaseModel, Field

from app.llm.citations import Claim, ask_for_json, keep_cited_claims
from app.llm.judge import ClaimVerdict, apply_judge
from app.llm.settings import LLMSettings, env_settings
from app.llm.prompts import (
    ANSWER_PROMPT_VERSION,
    ANSWER_SYSTEM_PROMPT,
    defuse,
    INSUFFICIENT_EVIDENCE,
    OUT_OF_SCOPE_MESSAGE,
    format_sources,
)


class AnswerStatus(StrEnum):
    ANSWERED = "answered"
    PARTIAL = "partial"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    OUT_OF_SCOPE = "out_of_scope"  # asked to diagnose or recommend treatment -> declined


class AIReply(BaseModel):
    """Exactly what we ask the AI to send back (see ANSWER_SYSTEM_PROMPT)."""

    status: AnswerStatus
    disagreements: list[Claim] = Field(default_factory=list)  # records that contradict each other
    claims: list[Claim] = Field(default_factory=list)
    missing_info: str | None = None
    suggested_followups: list[str] = Field(default_factory=list)


class Answer(AIReply):
    """The AI's reply after the source attribution check."""

    removed_claims: int = 0  # how many claims the check threw out (worth logging / showing)
    prompt_version: str = ANSWER_PROMPT_VERSION
    model: str | None = None  # None = no AI call was made (e.g. no records found)
    # Citation judge (only when live judging is on in AI settings):
    judged: bool = False  # True = the judge checked these claims
    judge_verdicts: list[ClaimVerdict] = Field(default_factory=list)  # one per claim BEFORE removal
    removed_by_judge: int = 0

    @property
    def text(self) -> str:
        """The answer as the therapist reads it: one claim per line, each with its [n] citations."""
        if self.status is AnswerStatus.INSUFFICIENT_EVIDENCE:
            return INSUFFICIENT_EVIDENCE
        if self.status is AnswerStatus.OUT_OF_SCOPE:
            # The decline wording comes from code, not the AI. Any cited facts follow it.
            facts = "\n".join(claim.render() for claim in self.claims)
            return f"{OUT_OF_SCOPE_MESSAGE}\n\nRelevant records:\n{facts}" if facts else OUT_OF_SCOPE_MESSAGE
        text = "\n".join(claim.render() for claim in self.claims)
        if self.status is AnswerStatus.PARTIAL and self.missing_info:
            text += f"\n\nNot found in the records: {self.missing_info}"
        return text


def answer_question(
    question: str,
    chunks: list[dict],
    llm: LLMSettings | None = None,
    history: list[tuple[str, str]] | None = None,
) -> Answer:
    """
    llm = which provider/model to use (the admin's AI settings); None = .env defaults.
    history = earlier (question, answer) turns of this conversation, oldest first, so a follow-up like
    "and last week?" can be understood. They are context only: claims must still quote the records.
    """
    # No records found? Don't even ask the AI. It would have nothing to base an answer on.
    if not chunks:
        return Answer(status=AnswerStatus.INSUFFICIENT_EVIDENCE)

    llm = llm or env_settings()
    user_message = f"Patient records:\n\n{format_sources(chunks)}\n\n{format_history(history)}Therapist question: {question}"
    reply = ask_for_json(ANSWER_SYSTEM_PROMPT, user_message, AIReply, llm=llm, purpose="answer")
    answer = check_source_attribution(reply, chunks)
    answer.model = llm.answer_model

    if llm.judge_live and answer.claims:
        kept, verdicts, judged = apply_judge(answer.claims, chunks, llm)
        answer.judged, answer.judge_verdicts = judged, verdicts
        answer.removed_by_judge = len(answer.claims) - len(kept)
        answer.claims = kept
        if not kept and answer.status is not AnswerStatus.OUT_OF_SCOPE:
            answer.status = AnswerStatus.INSUFFICIENT_EVIDENCE
    return answer


def format_history(history: list[tuple[str, str]] | None) -> str:
    """Earlier turns, clearly marked as NOT being records (they can't be cited; the quote check enforces that)."""
    if not history:
        return ""
    turns = "\n".join(f"Therapist: {defuse(q)}\nAssistant: {defuse(a)}" for q, a in history)
    return f"<conversation_so_far>\n{turns}\n</conversation_so_far>\n\n"


def check_source_attribution(reply: AIReply, chunks: list[dict]) -> Answer:
    """Keep only claims with at least one verified citation (real source + quote found in it)."""
    if reply.status is AnswerStatus.INSUFFICIENT_EVIDENCE:
        return Answer(status=AnswerStatus.INSUFFICIENT_EVIDENCE, missing_info=reply.missing_info)

    disagreements, removed = check_disagreements(reply.disagreements, chunks)
    kept, removed_claims = keep_cited_claims(reply.claims, chunks)
    kept, removed = disagreements + kept, removed + removed_claims
    if not kept and reply.status is not AnswerStatus.OUT_OF_SCOPE:  # a decline stands even with no facts
        return Answer(status=AnswerStatus.INSUFFICIENT_EVIDENCE, removed_claims=removed)

    return Answer(
        status=reply.status,
        claims=kept,
        missing_info=reply.missing_info,
        suggested_followups=reply.suggested_followups,
        removed_claims=removed,
    )


DISAGREE_LABEL = "Records disagree: "
_LABEL = re.compile(r"^\s*records disagree\s*[:\-–—]?\s*", re.IGNORECASE)


def check_disagreements(disagreements: list[Claim], chunks: list[dict]) -> tuple[list[Claim], int]:
    """
    Verified disagreements as ordinary claims labelled "Records disagree: ...". A disagreement needs
    verified quotes from at least two different records (one record can't disagree with itself).
    Returns (claims, how many were dropped).
    """
    kept, _ = keep_cited_claims(disagreements, chunks)
    files = lambda claim: {chunks[n - 1]["file_name"] for n in claim.sources}
    labelled = [
        Claim(text=DISAGREE_LABEL + _LABEL.sub("", claim.text), evidence=claim.evidence)
        for claim in kept
        if len(files(claim)) >= 2
    ]
    return labelled, len(disagreements) - len(labelled)
