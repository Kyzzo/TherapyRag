"""Date filtering and summary chunk selection, against a real in-memory Qdrant (no embedding model needed)."""

from datetime import date

import pytest

pytest.importorskip("qdrant_client")
from qdrant_client import QdrantClient

from app import config
from app.rag import retrieve, vector_store

VECTOR = [1.0] + [0.0] * (config.EMBEDDING_SIZE - 1)  # every chunk "means" the same; we only test filters

RECORDS = [
    # (patient_id, session_id, document_type, date, file_name)
    (1, None, "diagnosis_record", "2026-08-30", "dx.txt"),
    (1, 11, "session_transcript", "2026-09-05", "s1.txt"),
    (1, 12, "session_transcript", "2026-09-12", "s2.txt"),
    (1, None, "clinical_note", "2026-09-15", "phone.txt"),
    (1, 13, "session_transcript", "2026-09-19", "s3.txt"),
    (2, 21, "session_transcript", "2026-09-12", "other_patient.txt"),
]


@pytest.fixture(autouse=True)
def fresh_store(monkeypatch):
    monkeypatch.setattr(config, "QDRANT_URL", ":memory:")
    monkeypatch.setattr(config, "RERANKER_ENABLED", False)  # these tests check filters, not ranking
    monkeypatch.setattr(vector_store, "client", QdrantClient(location=":memory:"))
    monkeypatch.setattr(retrieve, "embed_query", lambda question: VECTOR)
    vector_store.ensure_collection()
    payloads = [
        {"patient_id": p, "session_id": s, "document_id": i, "document_type": t, "date": d,
         "file_name": f, "chunk_index": 0, "text": f}
        for i, (p, s, t, d, f) in enumerate(RECORDS, start=1)
    ]
    vector_store.store_chunks([VECTOR] * len(payloads), payloads)


def files(chunks: list[dict]) -> list[str]:
    return sorted(c["file_name"] for c in chunks)


def test_date_number():
    assert vector_store.date_number("2026-09-05") == 20260905
    assert vector_store.date_number(date(2026, 9, 5)) == 20260905


def test_no_filter_returns_all_of_this_patients_records_only():
    assert files(retrieve.find_relevant_chunks("q", 1, limit=20)) == ["dx.txt", "phone.txt", "s1.txt", "s2.txt", "s3.txt"]


def test_date_window_is_inclusive_on_both_ends():
    chunks = retrieve.find_relevant_chunks("q", 1, limit=20, date_from=date(2026, 9, 5), date_to=date(2026, 9, 15))
    assert files(chunks) == ["phone.txt", "s1.txt", "s2.txt"]


def test_only_date_to():
    assert files(retrieve.find_relevant_chunks("q", 1, limit=20, date_to=date(2026, 9, 4))) == ["dx.txt"]


def test_date_filter_never_drops_the_patient_filter():
    chunks = retrieve.find_relevant_chunks("q", 1, limit=20, date_from=date(2026, 9, 12), date_to=date(2026, 9, 12))
    assert files(chunks) == ["s2.txt"]  # patient 2's record on the same day is NOT included


def test_last_sessions_includes_non_session_records_in_the_window():
    # The 2 most recent sessions are 09-12 and 09-19, so the window starts 09-12 and includes the 09-15 phone note.
    assert files(retrieve.find_relevant_chunks("q", 1, limit=20, last_sessions=2)) == ["phone.txt", "s2.txt", "s3.txt"]


def test_last_sessions_more_than_exist_means_no_limit():
    assert len(retrieve.find_relevant_chunks("q", 1, limit=20, last_sessions=10)) == 5


def test_last_sessions_and_date_from_use_the_later_start():
    chunks = retrieve.find_relevant_chunks("q", 1, limit=20, last_sessions=3, date_from=date(2026, 9, 13))
    assert files(chunks) == ["phone.txt", "s3.txt"]


def test_list_patient_chunks_is_oldest_first():
    assert [c["file_name"] for c in vector_store.list_patient_chunks(1)] == [
        "dx.txt", "s1.txt", "s2.txt", "phone.txt", "s3.txt"
    ]


def test_session_chunks_are_only_that_session():
    assert files(retrieve.get_session_chunks(1, 12)) == ["s2.txt"]
    assert retrieve.get_session_chunks(1, 21) == []  # patient 2's session, asked for under patient 1


def test_overview_chunks_keep_background_and_newest_sessions_when_over_budget():
    chunks = retrieve.get_overview_chunks(1, max_chunks=3)
    # Budget 3: background gets up to half (1 -> dx.txt), the rest go to the 2 newest session records.
    assert [c["file_name"] for c in chunks] == ["dx.txt", "s2.txt", "s3.txt"]
