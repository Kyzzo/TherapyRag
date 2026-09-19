"""Ingestion worker: polls ingestion_jobs and runs parse -> chunk -> embed -> write chunks.

OWNER: Backend (Ryann) for the queue; RAG (Talan) for the pipeline steps in rag/.
Run with:  python -m app.worker
"""

import logging
import time

log = logging.getLogger("worker")

POLL_SECONDS = 2.0


def claim_next_job():
    """TODO: take one pending ingestion_jobs row (FOR UPDATE SKIP LOCKED) and mark it running."""
    return None


def process_job(job) -> None:
    """TODO: load document -> rag.parsing -> rag.chunking -> rag.embeddings -> insert chunks.

    Must be idempotent: delete and rewrite the document's chunks in one transaction.
    Never log document text.
    """
    raise NotImplementedError


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    log.info("ingestion worker started")
    while True:
        job = claim_next_job()
        if job is None:
            time.sleep(POLL_SECONDS)
            continue
        process_job(job)


if __name__ == "__main__":
    main()
