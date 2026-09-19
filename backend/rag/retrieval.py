"""Patient-scoped retrieval. OWNER: RAG (Talan).

Hard rule: `patient_id` is a REQUIRED argument and is always applied as
`WHERE patient_id = :patient_id`. There must be no code path that searches without it.
Plan (DESIGN.md 8.3): vector top-30 + full-text top-30, reciprocal-rank fusion, top-k=8,
drop chunks below a relevance floor. Empty result -> the LLM layer answers insufficient_evidence.
"""

from datetime import date
from uuid import UUID

from rag.types import DocType, RetrievedChunk


def retrieve(
    patient_id: UUID,
    query: str,
    *,
    k: int = 8,
    doc_types: list[DocType] | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[RetrievedChunk]:
    raise NotImplementedError("retrieval not implemented yet")


def fetch_patient_chunks(patient_id: UUID, *, token_budget: int = 12000) -> list[RetrievedChunk]:
    """Breadth retrieval for summaries/overviews: chunks in date order, not by similarity."""
    raise NotImplementedError("breadth retrieval not implemented yet")
