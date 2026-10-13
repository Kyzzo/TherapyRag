"""
Step 4 of ingestion (store) + the search used when a therapist asks a question.

Every stored chunk ("point" in Qdrant) has:
  - a vector   (the meaning, as numbers)
  - a payload  (labels: patient_id, document_id, date, text, ...)
"""

import uuid

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, FieldCondition, Filter, MatchValue, PointStruct, VectorParams

from app import config

# QDRANT_URL is a server address (http://localhost:6333), or ":memory:" for a temporary in-memory database (no Docker)
client = QdrantClient(location=config.QDRANT_URL)


def ensure_collection() -> None:
    """Creates the Qdrant collection (like a table) if it doesn't exist yet."""
    if client.collection_exists(config.QDRANT_COLLECTION):
        return
    client.create_collection(
        collection_name=config.QDRANT_COLLECTION,
        vectors_config=VectorParams(size=config.EMBEDDING_SIZE, distance=Distance.COSINE),
    )
    # An index on patient_id makes the patient filter fast (only the Qdrant server supports it).
    if config.QDRANT_URL != ":memory:":
        client.create_payload_index(config.QDRANT_COLLECTION, field_name="patient_id", field_schema="integer")


def store_chunks(vectors: list[list[float]], payloads: list[dict]) -> None:
    points = [
        PointStruct(id=str(uuid.uuid4()), vector=vector, payload=payload)
        for vector, payload in zip(vectors, payloads)
    ]
    client.upsert(collection_name=config.QDRANT_COLLECTION, points=points)


def search_patient_chunks(query_vector: list[float], patient_id: int, limit: int = 8) -> list[dict]:
    """
    Finds the chunks closest in meaning to the question, for ONE patient only.

    ⚠️ SECURITY: the patient_id filter below is what stops one patient's records
    from leaking into another patient's answers. NEVER remove it.
    """
    only_this_patient = Filter(must=[FieldCondition(key="patient_id", match=MatchValue(value=patient_id))])
    results = client.query_points(
        collection_name=config.QDRANT_COLLECTION,
        query=query_vector,
        query_filter=only_this_patient,
        limit=limit,
        with_payload=True,
    )
    return [{"chunk_id": str(point.id), "score": point.score, **point.payload} for point in results.points]
