"""
Shared by answers and summaries:
  - Claim: one statement + the numbers of the sources that support it
  - keep_cited_claims: the source attribution check (done in code, not trusted to the prompt)
  - ask_for_json: ask the AI for JSON of a given shape, with one retry
"""

import re
from typing import TypeVar

from pydantic import BaseModel, Field, ValidationError

from app.llm.client import ask_llm_json

# Finds citation markers like "[2]" that the AI sometimes leaves inside claim text.
_CITATION_MARKER = re.compile(r"\s*\[(\d+)\]")

Reply = TypeVar("Reply", bound=BaseModel)


class Claim(BaseModel):
    text: str
    sources: list[int] = Field(default_factory=list)  # 1 = the first chunk we sent, like [1]

    def render(self) -> str:
        return self.text + "".join(f"[{n}]" for n in self.sources)


class AIFormatError(Exception):
    """The AI did not send valid JSON of the expected shape, even after a retry."""


def keep_cited_claims(claims: list[Claim], source_count: int) -> tuple[list[Claim], int]:
    """
    Keeps only claims that cite at least one source we actually gave the AI (1..source_count).
    Invalid numbers are removed from a claim; a claim left with no valid source is dropped.
    Returns (kept claims, how many were dropped).
    """
    kept: list[Claim] = []
    for claim in claims:
        # Markers written inside the text ("...anxiety [2].") count as citations too.
        cited = set(claim.sources) | {int(n) for n in _CITATION_MARKER.findall(claim.text)}
        text = _CITATION_MARKER.sub("", claim.text).strip()
        valid = sorted(n for n in cited if 1 <= n <= source_count)
        if text and valid:
            kept.append(Claim(text=text, sources=valid))
    return kept, len(claims) - len(kept)


def ask_for_json(
    system_prompt: str, user_message: str, shape: type[Reply], attempts: int = 2, model: str | None = None
) -> Reply:
    message = user_message
    for _ in range(attempts):
        raw = ask_llm_json(system_prompt, message, model=model)
        try:
            return shape.model_validate_json(raw)  # fails on bad JSON AND on missing/wrong fields
        except ValidationError as error:
            # Retry with the problem spelled out. Resending the same request tends to get the same mistake.
            message = f"{user_message}\n\nYour previous reply was rejected: {_describe(error)}\nReply again with JSON in exactly the required shape."
    raise AIFormatError(f"The AI did not return valid JSON after {attempts} attempts.")


def _describe(error: ValidationError) -> str:
    """Short, patient-data-free description of what was wrong, e.g. "status: Input should be 'answered', ..."."""
    problems = []
    for item in error.errors()[:3]:
        where = ".".join(str(part) for part in item["loc"]) or "reply"
        problems.append(f"{where}: {item['msg']}")
    return "; ".join(problems)
