"""The answer object (DESIGN.md 9.2): a frozen contract between LLM, Backend and Frontend."""

from enum import StrEnum

from pydantic import BaseModel, Field


class AnswerStatus(StrEnum):
    ANSWERED = "answered"
    PARTIAL = "partial"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"


class Claim(BaseModel):
    text: str
    sources: list[str] = Field(default_factory=list, description="Source tags such as 'S1', 'S2'")


class AnswerObject(BaseModel):
    status: AnswerStatus
    answer: str = ""
    claims: list[Claim] = Field(default_factory=list)
    missing_info: str | None = None
    suggested_followups: list[str] = Field(default_factory=list)


class Citation(BaseModel):
    """What the API returns per source after S# tags are resolved to real chunks."""

    tag: str
    chunk_id: str
    document_id: str
    title: str
    session_date: str | None = None
    page_number: int | None = None
    quote_snippet: str
