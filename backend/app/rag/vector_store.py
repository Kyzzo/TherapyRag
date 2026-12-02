"""
Step 4 of ingestion (store) + the searches used when a therapist asks a question or wants a summary.

Every stored chunk ("point" in Qdrant) has:
  - a vector   (the meaning, as numbers)
  - a payload  (labels: patient_id, document_id, date, text, ...)
"""

import uuid
from datetime import date

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    Range,
    VectorParams,
)

from app import config

# QDRANT_URL is a server address (http://localhost:6333), or ":memory:" for a temporary in-memory database (no Docker)
# QDRANT_API_KEY: only for Qdrant Cloud (https://...cloud.qdrant.io:6333)
client = QdrantClient(location=config.QDRANT_URL, api_key=config.QDRANT_API_KEY)


# Every payload field we filter on. Qdrant Cloud runs in "strict mode", which REJECTS a filter on a field
# without an index ("Index required but not found"), so a field missing here breaks that feature in the cloud
# while still working locally. Add new filter fields here.
INDEXED_FIELDS = ("patient_id", "date_number", "session_id", "document_id")


def ensure_collection() -> None:
    """Creates the Qdrant collection (like a table) if it doesn't exist yet, and any missing indexes."""
    if not client.collection_exists(config.QDRANT_COLLECTION):
        client.create_collection(
            collection_name=config.QDRANT_COLLECTION,
            vectors_config=VectorParams(size=config.EMBEDDING_SIZE, distance=Distance.COSINE),
        )
    # Indexes only exist on a Qdrant server. Checked on EVERY start, so an older collection gets new indexes too.
    if config.QDRANT_URL != ":memory:":
        existing = client.get_collection(config.QDRANT_COLLECTION).payload_schema or {}
        for field in INDEXED_FIELDS:
            if field not in existing:
                client.create_payload_index(config.QDRANT_COLLECTION, field_name=field, field_schema="integer", wait=True)


def date_number(value: date | str) -> int:
    """2026-09-05 -> 20260905. Numbers can be range-filtered (>=, <=); date strings can't be, reliably."""
    text = value.isoformat() if isinstance(value, date) else value
    return int(text[:10].replace("-", ""))


def store_chunks(vectors: list[list[float]], payloads: list[dict]) -> None:
    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=vector,
            payload={**payload, "date_number": date_number(payload["date"])},
        )
        for vector, payload in zip(vectors, payloads)
    ]
    client.upsert(collection_name=config.QDRANT_COLLECTION, points=points)


def patient_filter(
    patient_id: int,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    session_id: int | None = None,
) -> Filter:
    """
    ⚠️ SECURITY: every search starts from this filter. The patient_id condition is what
    stops one patient's records from leaking into another patient's answers. NEVER remove it.
    The other conditions only narrow the results further.
    """
    conditions = [FieldCondition(key="patient_id", match=MatchValue(value=patient_id))]
    if date_from or date_to:
        conditions.append(FieldCondition(
            key="date_number",
            range=Range(
                gte=date_number(date_from) if date_from else None,
                lte=date_number(date_to) if date_to else None,
            ),
        ))
    if session_id is not None:
        conditions.append(FieldCondition(key="session_id", match=MatchValue(value=session_id)))
    return Filter(must=conditions)


def search_patient_chunks(
    query_vector: list[float],
    patient_id: int,
    limit: int = 8,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    min_score: float | None = None,
) -> list[dict]:
    """Finds the chunks closest in meaning to the question, for ONE patient only (optionally above min_score)."""
    results = client.query_points(
        collection_name=config.QDRANT_COLLECTION,
        query=query_vector,
        query_filter=patient_filter(patient_id, date_from=date_from, date_to=date_to),
        limit=limit,
        score_threshold=min_score,
        with_payload=True,
    )
    return [{"chunk_id": str(point.id), "score": point.score, **point.payload} for point in results.points]


def list_patient_chunks(
    patient_id: int,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    session_id: int | None = None,
) -> list[dict]:
    """
    EVERY chunk for ONE patient (optionally narrowed), oldest first. No question needed.
    Used for summaries, which need the whole picture, not just the chunks closest to one question.
    """
    chunks: list[dict] = []
    offset = None
    while True:
        points, offset = client.scroll(
            collection_name=config.QDRANT_COLLECTION,
            scroll_filter=patient_filter(patient_id, date_from=date_from, date_to=date_to, session_id=session_id),
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        # score is 1.0 because these weren't ranked by a question; every one is included on purpose.
        chunks += [{"chunk_id": str(point.id), "score": 1.0, **point.payload} for point in points]
        if offset is None:
            break
    chunks.sort(key=lambda c: (c["date"], c["document_id"], c.get("chunk_index", 0)))
    return chunks

def delete_patient_chunks(patient_id: int) -> None:
    client.delete(
        collection_name=config.QDRANT_COLLECTION,
        points_selector=patient_filter(patient_id),
        wait=True,
    )


def delete_document_chunks(patient_id: int, document_id: int) -> None:
    """Removes ONE document's chunks (document deleted, or about to be processed again)."""
    selector = patient_filter(patient_id)
    selector.must.append(FieldCondition(key="document_id", match=MatchValue(value=document_id)))
    client.delete(collection_name=config.QDRANT_COLLECTION, points_selector=selector, wait=True)
