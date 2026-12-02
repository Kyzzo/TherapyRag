"""Question -> the most relevant chunks for ONE patient. Also: which chunks to use for summaries."""

from datetime import date

from app import config
from app.rag.embeddings import embed_query
from app.rag.rerank import rerank
from app.rag.vector_store import list_patient_chunks, search_patient_chunks


def find_relevant_chunks(
    question: str,
    patient_id: int,
    limit: int = 8,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
    last_sessions: int | None = None,
    min_score: float | None = None,
    rerank_results: bool | None = None,
) -> list[dict]:
    """
    Chunks scoring below min_score (default config.RELEVANCE_FLOOR) are dropped, so fewer than
    `limit` chunks can come back, or none at all (then the AI isn't called: insufficient evidence).

    Reranking (default config.RERANKER_ENABLED): vector search finds config.RERANK_CANDIDATES chunks,
    then a local cross-encoder keeps the best `limit` (see app/rag/rerank.py). "score" stays the
    vector score (the floor uses it); reranked chunks also get "rerank_score".

    Each returned chunk is a dict like:
      {"chunk_id", "score", "text", "patient_id", "document_id", "session_id",
       "file_name", "date", "date_number", "document_type", "page_number", "chunk_index"}

    Optional filters (only records inside the window are searched):
      date_from / date_to   inclusive dates, e.g. "since September 20"
      last_sessions=6       "the past 6 sessions": starts the window at the 6th most recent session.
                            Non-session records (phone notes, messages) inside that window are included.
                            If date_from is also given, the later of the two start dates wins.
    """
    if last_sessions:
        session_start = start_of_last_sessions(patient_id, last_sessions)
        if session_start and (date_from is None or session_start > date_from):
            date_from = session_start

    floor = config.RELEVANCE_FLOOR if min_score is None else min_score
    use_reranker = config.RERANKER_ENABLED if rerank_results is None else rerank_results
    candidates = search_patient_chunks(
        embed_query(question),
        patient_id,
        max(limit, config.RERANK_CANDIDATES) if use_reranker else limit,
        date_from=date_from,
        date_to=date_to,
        min_score=floor,
    )
    return rerank(question, candidates, limit) if use_reranker else candidates


def is_session_record(chunk: dict) -> bool:
    return chunk.get("session_id") is not None or chunk.get("document_type") == "session_transcript"


def start_of_last_sessions(patient_id: int, count: int) -> date | None:
    """
    The date of the `count`-th most recent session, or None if the patient has fewer sessions than that.
    Sessions are counted by session ID, so two sessions on the same day count as two. (Transcripts without a
    session ID, e.g. the demo index, fall back to one session per date.)
    """
    sessions: dict[object, str] = {}
    for chunk in list_patient_chunks(patient_id):
        if is_session_record(chunk):
            key = chunk.get("session_id") or ("date", chunk["date"])
            sessions[key] = min(sessions.get(key, chunk["date"]), chunk["date"])
    session_dates = sorted(sessions.values(), reverse=True)
    if len(session_dates) < count:
        return None  # fewer sessions than asked for -> no limit needed
    return date.fromisoformat(session_dates[count - 1])


def get_session_chunks(patient_id: int, session_id: int) -> list[dict]:
    """Every chunk of ONE session's documents, in order. Used for the session summary."""
    return list_patient_chunks(patient_id, session_id=session_id)


def get_overview_chunks(patient_id: int, max_chunks: int = 30) -> list[dict]:
    """
    Chunks for the patient overview, oldest first.

    The overview needs breadth (intake, diagnoses, every stage of treatment), so this lists the
    patient's records instead of searching with one question. If there are too many to send:
      - keep the non-session records first (intake, diagnosis, notes), up to half the budget,
      - fill the rest with the MOST RECENT session chunks.
    """
    chunks = list_patient_chunks(patient_id)
    if len(chunks) <= max_chunks:
        return chunks

    background = [c for c in chunks if not is_session_record(c)][: max_chunks // 2]
    sessions = [c for c in chunks if is_session_record(c)]
    room = max_chunks - len(background)
    keep = background + (sessions[-room:] if room > 0 else [])
    return sorted(keep, key=lambda c: (c["date"], c["document_id"], c.get("chunk_index", 0)))
