"""
Shared by answers and summaries:
  - Claim: one statement + its evidence (source number + an exact quote from that source)
  - keep_cited_claims: the source attribution check (done in code, not trusted to the prompt)
  - ask_for_json: ask the AI for JSON of a given shape, with one retry

Why quotes? Checking only that "[3]" exists lets a claim cite a real source that doesn't say what
the claim says. Requiring a quote copied word for word from source 3, and checking that it really
is in source 3, catches that without any extra AI calls.
"""

import re
from typing import TypeVar

from pydantic import BaseModel, Field, ValidationError

from app.llm.client import ask_llm_json
from app.llm.settings import LLMSettings

# Finds citation markers like "[2]" that the AI sometimes leaves inside claim text.
_CITATION_MARKER = re.compile(r"\s*\[(\d+)\]")

MIN_QUOTE_WORDS = 3  # shorter quotes ("the patient") would match almost anything

Reply = TypeVar("Reply", bound=BaseModel)


class Evidence(BaseModel):
    source: int  # 1 = the first chunk we sent, like [1]
    quote: str = ""  # words copied exactly from that source


class Claim(BaseModel):
    text: str
    evidence: list[Evidence] = Field(default_factory=list)

    @property
    def sources(self) -> list[int]:
        return sorted({e.source for e in self.evidence})

    def render(self) -> str:
        return self.text + "".join(f"[{n}]" for n in self.sources)


class AIFormatError(Exception):
    """The AI did not send valid JSON of the expected shape, even after a retry."""


def _normalize(text: str) -> str:
    """Lowercase, straighten quote marks and dashes, collapse spaces: so formatting differences don't count."""
    text = text.lower()
    text = text.translate(str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"}))
    return re.sub(r"\s+", " ", text).strip()


def quote_is_in(quote: str, source_text: str) -> bool:
    """True if `quote` appears in `source_text` (pieces split by "..." must appear in order)."""
    pieces = [p.strip(" .,;:!?\"'") for p in re.split(r"\.\.\.|…", _normalize(quote))]
    pieces = [p for p in pieces if p]
    if not pieces or sum(len(p.split()) for p in pieces) < MIN_QUOTE_WORDS:
        return False
    source = _normalize(source_text)
    position = 0
    for piece in pieces:
        found = source.find(piece, position)
        if found < 0:
            return False
        position = found + len(piece)
    return True


def keep_cited_claims(claims: list[Claim], chunks: list[dict]) -> tuple[list[Claim], int]:
    """
    Keeps only claims backed by at least one VERIFIED citation: a source we actually sent
    (1..len(chunks)) whose text really contains the quoted words. Unverified citations are removed
    from a claim; a claim left with none is dropped. Returns (kept claims, how many were dropped).
    """
    kept: list[Claim] = []
    for claim in claims:
        text = _CITATION_MARKER.sub("", claim.text).strip()  # markers in the text carry no quote, so they don't count
        verified: dict[int, Evidence] = {}
        for evidence in claim.evidence:
            n = evidence.source
            if n not in verified and 1 <= n <= len(chunks) and quote_is_in(evidence.quote, chunks[n - 1]["text"]):
                verified[n] = Evidence(source=n, quote=evidence.quote.strip())
        if text and verified:
            kept.append(Claim(text=text, evidence=[verified[n] for n in sorted(verified)]))
    return kept, len(claims) - len(kept)


def ask_for_json(
    system_prompt: str,
    user_message: str,
    shape: type[Reply],
    attempts: int = 2,
    *,
    llm: LLMSettings | None = None,
    purpose: str = "answer",
) -> Reply:
    message = user_message
    problem = ""
    for _ in range(attempts):
        raw = ask_llm_json(system_prompt, message, llm=llm, purpose=purpose)
        try:
            return shape.model_validate_json(extract_json(raw))  # fails on bad JSON AND on missing/wrong fields
        except ValidationError as error:
            # Retry with the problem spelled out. Resending the same request tends to get the same mistake.
            problem = _describe(error)
            message = f"{user_message}\n\nYour previous reply was rejected: {problem}\nReply again with JSON in exactly the required shape."
    raise AIFormatError(f"The AI did not return valid JSON after {attempts} attempts. Last problem: {problem}")


def extract_json(raw: str) -> str:
    """
    The JSON object inside a reply. Models without JSON mode (many local ones) often wrap it in
    ```json fences or add a sentence before it; this keeps just the {...} part.
    """
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fenced:
        return fenced.group(1)
    start, end = text.find("{"), text.rfind("}")
    return text[start : end + 1] if start != -1 and end > start else text


def _describe(error: ValidationError) -> str:
    """
    Short description of what was wrong, e.g. "status: Input should be 'answered', ...".
    Never includes the reply's own text (which could contain patient data), so it's safe to log:
      - location parts that aren't short field names (e.g. the AI used a sentence as a JSON key) become "<key>"
      - pydantic's messages describe what was EXPECTED (enum messages list the allowed values, not the input)
    """
    problems = []
    for item in error.errors()[:3]:
        parts = [str(p) if isinstance(p, int) or _FIELD_NAME.fullmatch(str(p)) else "<key>" for p in item["loc"]]
        where = ".".join(parts) or "reply"
        problems.append(f"{where}: {item['type']}" if item["type"] == "json_invalid" else f"{where}: {item['msg']}")
    return "; ".join(problems)


_FIELD_NAME = re.compile(r"[a-z_]{1,40}")  # what our own JSON keys look like ("status", "recent_sessions")
