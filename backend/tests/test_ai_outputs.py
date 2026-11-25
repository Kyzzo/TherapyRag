"""
Saving and reading back AI outputs through the real API routes (app/routers/chat.py).

Uses an in-memory SQLite database. Sign-in, retrieval, and the AI itself are faked,
so this runs without Docker, Clerk, or an OpenAI key.
"""

import json
from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.llm import citations
from app.llm.prompts import ANSWER_PROMPT_VERSION, OVERVIEW_PROMPT_VERSION, SESSION_SUMMARY_PROMPT_VERSION
from app.models import AIOutput, Patient, Therapist, TherapistPatientAccess, TherapySession
from app.routers import chat
from app.security import get_current_therapist

CHUNK = {
    "chunk_id": "c1", "score": 0.9, "document_id": 1, "session_id": None, "file_name": "s1.txt",
    "date": "2026-09-05", "document_type": "session_transcript",
    "text": "Patient reports increased work stress this week. Homework: set a 10 p.m. work cutoff.",
}
EVIDENCE = {"source": 1, "quote": "increased work stress this week"}


@pytest.fixture
def setup(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = Session(engine)

    me, other = Therapist(name="Me", email="me@test.dev"), Therapist(name="Other", email="other@test.dev")
    mine, theirs = Patient(name="Mine"), Patient(name="Theirs")
    db.add_all([me, other, mine, theirs])
    db.flush()
    db.add_all([
        TherapistPatientAccess(therapist_id=me.therapist_id, patient_id=mine.patient_id),
        TherapistPatientAccess(therapist_id=other.therapist_id, patient_id=theirs.patient_id),
    ])
    my_session = TherapySession(patient_id=mine.patient_id, therapist_id=me.therapist_id, session_date=date(2026, 9, 5))
    their_session = TherapySession(patient_id=theirs.patient_id, therapist_id=other.therapist_id, session_date=date(2026, 9, 5))
    db.add_all([my_session, their_session])
    db.commit()

    app = FastAPI()
    app.include_router(chat.router)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_therapist] = lambda: db.get(Therapist, me.therapist_id)

    # Fake retrieval (always one chunk) and a fake AI that cites it properly.
    monkeypatch.setattr(chat, "get_overview_chunks", lambda patient_id: [CHUNK])
    monkeypatch.setattr(chat, "get_session_chunks", lambda patient_id, session_id: [CHUNK])
    monkeypatch.setattr(chat, "find_relevant_chunks", lambda *args, **kwargs: [CHUNK])
    replies = []

    def fake_ai(system_prompt, user_message, **kwargs):
        return replies.pop(0) if replies else json.dumps({
            "status": "answered",
            "claims": [{"text": "Work stress increased.", "evidence": [EVIDENCE]}],
            "sections": {"background": [{"text": "Work stress increased.", "evidence": [EVIDENCE]}],
                         "topics": [{"text": "Work stress increased.", "evidence": [EVIDENCE]}]},
        })

    monkeypatch.setattr(citations, "ask_llm_json", fake_ai)
    yield TestClient(app), db, mine.patient_id, theirs.patient_id, my_session.session_id, their_session.session_id
    db.close()


def test_overview_is_saved_and_read_back(setup):
    client, db, patient, *_ = setup
    assert client.get(f"/patients/{patient}/overview").status_code == 404  # nothing generated yet

    made = client.post(f"/patients/{patient}/overview").json()
    loaded = client.get(f"/patients/{patient}/overview").json()
    assert loaded == made  # GET returns exactly what POST returned
    assert loaded["prompt_version"] == OVERVIEW_PROMPT_VERSION
    assert loaded["generated_at"]
    assert loaded["sections"][0]["claims"][0]["evidence"][0]["quote"] == EVIDENCE["quote"]
    assert loaded["sources"][0]["file_name"] == "s1.txt"


def test_session_summaries_are_saved_and_listed_newest_only(setup):
    client, db, patient, _, session, _ = setup
    assert client.get(f"/patients/{patient}/sessions/{session}/summary").status_code == 404
    assert client.get(f"/patients/{patient}/session-summaries").json() == []

    client.post(f"/patients/{patient}/sessions/{session}/summary")
    second = client.post(f"/patients/{patient}/sessions/{session}/summary").json()  # regenerate

    listed = client.get(f"/patients/{patient}/session-summaries").json()
    assert len(listed) == 1  # only the latest per session
    assert listed[0]["session_id"] == session
    assert listed[0]["summary"]["generated_at"] == second["generated_at"]
    assert client.get(f"/patients/{patient}/sessions/{session}/summary").json() == second
    assert db.scalars(select(AIOutput).where(AIOutput.kind == "session_summary")).all()[0].prompt_version == (
        SESSION_SUMMARY_PROMPT_VERSION
    )


def test_session_summary_of_another_patients_session_is_404(setup):
    client, _, patient, _, _, their_session = setup
    assert client.post(f"/patients/{patient}/sessions/{their_session}/summary").status_code == 404
    assert client.get(f"/patients/{patient}/sessions/{their_session}/summary").status_code == 404


def test_cannot_read_another_therapists_patients_summaries(setup):
    client, _, _, their_patient, _, their_session = setup
    assert client.get(f"/patients/{their_patient}/overview").status_code == 403
    assert client.get(f"/patients/{their_patient}/session-summaries").status_code == 403
    assert client.post(f"/patients/{their_patient}/sessions/{their_session}/summary").status_code == 403


def test_answers_are_saved_with_prompt_version_and_message(setup):
    client, db, patient, *_ = setup
    response = client.post(f"/patients/{patient}/chat", json={"question": "Stressors?"}).json()
    assert response["prompt_version"] == ANSWER_PROMPT_VERSION
    assert response["claims"][0]["evidence"][0]["quote"] == EVIDENCE["quote"]

    row = db.scalars(select(AIOutput).where(AIOutput.kind == "answer")).one()
    assert row.message_id is not None
    assert row.status == "answered"
    assert row.text == response["answer"]
    assert row.prompt_version == ANSWER_PROMPT_VERSION



def test_reopened_chat_keeps_each_answers_sources(setup):
    client, db, patient, *_ = setup
    answer = client.post(f"/patients/{patient}/chat", json={"question": "Stressors?"}).json()
    messages = client.get(f"/conversations/{answer['conversation_id']}/messages").json()
    question, reply = messages
    assert question["sender_type"] == "therapist" and question["sources"] == []
    assert reply["sender_type"] == "ai" and reply["sources"] == answer["sources"]
    assert reply["sources"][0]["file_name"] == "s1.txt"
