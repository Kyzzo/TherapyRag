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
  5. Build the text the therapist sees ONLY from the claims that passed the check.
"""

from enum import StrEnum

from pydantic import BaseModel, Field

from app import config
from app.llm.citations import Claim, ask_for_json, keep_cited_claims
from app.llm.prompts import (
    ANSWER_PROMPT_VERSION,
    ANSWER_SYSTEM_PROMPT,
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
    claims: list[Claim] = Field(default_factory=list)
    missing_info: str | None = None
    suggested_followups: list[str] = Field(default_factory=list)


class Answer(AIReply):
    """The AI's reply after the source attribution check."""

    removed_claims: int = 0  # how many claims the check threw out (worth logging / showing)
    prompt_version: str = ANSWER_PROMPT_VERSION
    model: str | None = None  # None = no AI call was made (e.g. no records found)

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


def answer_question(question: str, chunks: list[dict]) -> Answer:
    # No records found? Don't even ask the AI. It would have nothing to base an answer on.
    if not chunks:
        return Answer(status=AnswerStatus.INSUFFICIENT_EVIDENCE)

    user_message = f"Patient records:\n\n{format_sources(chunks)}\n\nTherapist question: {question}"
    reply = ask_for_json(ANSWER_SYSTEM_PROMPT, user_message, AIReply, model=config.OPENAI_ANSWER_MODEL)
    answer = check_source_attribution(reply, chunks)
    answer.model = config.OPENAI_ANSWER_MODEL
    return answer


def check_source_attribution(reply: AIReply, chunks: list[dict]) -> Answer:
    """Keep only claims with at least one verified citation (real source + quote found in it)."""
    if reply.status is AnswerStatus.INSUFFICIENT_EVIDENCE:
        return Answer(status=AnswerStatus.INSUFFICIENT_EVIDENCE, missing_info=reply.missing_info)

    kept, removed = keep_cited_claims(reply.claims, chunks)
    if not kept and reply.status is not AnswerStatus.OUT_OF_SCOPE:  # a decline stands even with no facts
        return Answer(status=AnswerStatus.INSUFFICIENT_EVIDENCE, removed_claims=removed)

    return Answer(
        status=reply.status,
        claims=kept,
        missing_info=reply.missing_info,
        suggested_followups=reply.suggested_followups,
        removed_claims=removed,
    )
