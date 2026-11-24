"""
One-time fix for chunks stored before date filtering existed.

Date filtering needs a `date_number` label on every chunk (2026-09-05 -> 20260905). Chunks ingested
before that change only have `date`. This adds `date_number` from `date` in place, with no
re-extracting or re-embedding. Safe to run more than once: chunks that already have it are skipped.

Run from the backend folder, with Qdrant running (docker compose up -d qdrant):
    python -m scripts.backfill_date_number
"""

from collections import defaultdict

from qdrant_client.models import IsEmptyCondition, Filter, PayloadField

from app import config
from app.rag.vector_store import client, date_number


def backfill() -> int:
    if not client.collection_exists(config.QDRANT_COLLECTION):
        print(f"No '{config.QDRANT_COLLECTION}' collection at {config.QDRANT_URL}. Nothing to do.")
        return 0

    missing = Filter(must=[IsEmptyCondition(is_empty=PayloadField(key="date_number"))])
    ids_by_number: dict[int, list] = defaultdict(list)
    skipped = 0
    offset = None
    while True:
        points, offset = client.scroll(
            collection_name=config.QDRANT_COLLECTION,
            scroll_filter=missing,
            limit=256,
            offset=offset,
            with_payload=["date"],
            with_vectors=False,
        )
        for point in points:
            if point.payload.get("date"):
                ids_by_number[date_number(point.payload["date"])].append(point.id)
            else:
                skipped += 1
        if offset is None:
            break

    for number, ids in ids_by_number.items():
        client.set_payload(collection_name=config.QDRANT_COLLECTION, payload={"date_number": number}, points=ids)

    if config.QDRANT_URL != ":memory:":
        client.create_payload_index(config.QDRANT_COLLECTION, field_name="date_number", field_schema="integer")

    updated = sum(len(ids) for ids in ids_by_number.values())
    print(f"Added date_number to {updated} chunk(s).")
    if skipped:
        print(f"WARNING: {skipped} chunk(s) have no date and were left alone; re-ingest those documents.")
    return updated


if __name__ == "__main__":
    backfill()
