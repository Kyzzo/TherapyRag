"""Structured answers + the source attribution check. The AI is faked, so no API key is needed."""

import json

import pytest

from app.llm import citations
from app.llm.answer import AIReply, AnswerStatus, answer_question, check_source_attribution
from app.llm.citations import AIFormatError
from app.llm.prompts import INSUFFICIENT_EVIDENCE, OUT_OF_SCOPE_MESSAGE

CHUNKS = [
    {"document_type": "diagnosis_record", "date": "2026-09-01", "file_name": "dx.txt", "text": "GAD diagnosed."},
    {"document_type": "session_note", "date": "2026-09-12", "file_name": "s1.txt", "text": "Work stress."},
]


def fake_ai(monkeypatch, *replies: str) -> list[str]:
    """Make the AI return these replies in order. Returns a list that records each call."""
    calls: list[str] = []
    queue = list(replies)

    def fake_ask_llm_json(system_prompt: str, user_message: str, model: str | None = None) -> str:
        calls.append(user_message)
        return queue.pop(0)

    monkeypatch.setattr(citations, "ask_llm_json", fake_ask_llm_json)
    return calls


def reply(status="answered", claims=(), **extra) -> AIReply:
    return AIReply.model_validate({"status": status, "claims": list(claims), **extra})


# ---------- Source attribution check ----------

def test_valid_claims_are_kept():
    result = check_source_attribution(reply(claims=[{"text": "Diagnosed with GAD.", "sources": [1]}]), source_count=2)
    assert result.status is AnswerStatus.ANSWERED
    assert [c.sources for c in result.claims] == [[1]]
    assert result.removed_claims == 0


def test_out_of_range_source_is_removed_from_a_claim():
    result = check_source_attribution(reply(claims=[{"text": "Work stress.", "sources": [2, 7]}]), source_count=2)
    assert result.claims[0].sources == [2]


@pytest.mark.parametrize("sources", [[], [0], [3], [-1]])
def test_claim_without_a_valid_source_is_dropped(sources):
    claims = [{"text": "Diagnosed with GAD.", "sources": [1]}, {"text": "Made-up fact.", "sources": sources}]
    result = check_source_attribution(reply(claims=claims), source_count=2)
    assert [c.text for c in result.claims] == ["Diagnosed with GAD."]
    assert result.removed_claims == 1


def test_no_valid_claims_left_means_insufficient_evidence():
    result = check_source_attribution(reply(claims=[{"text": "Made-up fact.", "sources": [9]}]), source_count=2)
    assert result.status is AnswerStatus.INSUFFICIENT_EVIDENCE
    assert result.claims == []
    assert result.text == INSUFFICIENT_EVIDENCE


def test_markers_inside_claim_text_are_checked_and_moved_to_sources():
    claims = [{"text": "Diagnosed with GAD [1]. Also [9].", "sources": []}]
    result = check_source_attribution(reply(claims=claims), source_count=2)
    assert result.claims[0].text == "Diagnosed with GAD. Also."
    assert result.claims[0].sources == [1]  # [9] was not a real source


def test_duplicate_sources_are_merged_and_sorted():
    result = check_source_attribution(reply(claims=[{"text": "Fact.", "sources": [2, 1, 2]}]), source_count=2)
    assert result.claims[0].sources == [1, 2]


def test_insufficient_evidence_ignores_any_claims():
    result = check_source_attribution(
        reply(status="insufficient_evidence", claims=[{"text": "Fact.", "sources": [1]}]), source_count=2
    )
    assert result.claims == []


def test_out_of_scope_uses_fixed_decline_and_keeps_cited_facts():
    claims = [{"text": "No current medications.", "sources": [1]}, {"text": "Start an SSRI.", "sources": []}]
    result = check_source_attribution(reply(status="out_of_scope", claims=claims), source_count=2)
    assert result.status is AnswerStatus.OUT_OF_SCOPE
    assert result.text == f"{OUT_OF_SCOPE_MESSAGE}\n\nRelevant records:\nNo current medications.[1]"


def test_out_of_scope_with_no_valid_facts_is_still_a_decline():
    result = check_source_attribution(reply(status="out_of_scope"), source_count=2)
    assert result.status is AnswerStatus.OUT_OF_SCOPE
    assert result.text == OUT_OF_SCOPE_MESSAGE


def test_answer_text_shows_each_claim_with_its_citations():
    claims = [{"text": "Diagnosed with GAD.", "sources": [1]}, {"text": "Reports work stress.", "sources": [1, 2]}]
    result = check_source_attribution(reply(status="partial", claims=claims, missing_info="No medication history."), 2)
    assert result.text == (
        "Diagnosed with GAD.[1]\nReports work stress.[1][2]\n\nNot found in the records: No medication history."
    )


# ---------- answer_question (structured output from the AI) ----------

def test_no_chunks_means_no_ai_call(monkeypatch):
    calls = fake_ai(monkeypatch)
    result = answer_question("Anything?", [])
    assert result.status is AnswerStatus.INSUFFICIENT_EVIDENCE
    assert calls == []


def test_json_reply_becomes_a_checked_answer(monkeypatch):
    fake_ai(monkeypatch, json.dumps({
        "status": "answered",
        "claims": [{"text": "Diagnosed with GAD.", "sources": [1]}, {"text": "Invented.", "sources": [5]}],
        "missing_info": None,
        "suggested_followups": ["When did symptoms start?"],
    }))
    result = answer_question("Diagnosis?", CHUNKS)
    assert [c.text for c in result.claims] == ["Diagnosed with GAD."]
    assert result.removed_claims == 1
    assert result.suggested_followups == ["When did symptoms start?"]


@pytest.mark.parametrize("bad_reply", ["not json", '{"claims": []}', '{"status": "maybe"}'])
def test_bad_reply_is_retried_once(monkeypatch, bad_reply):
    good = json.dumps({"status": "answered", "claims": [{"text": "Work stress.", "sources": [2]}]})
    calls = fake_ai(monkeypatch, bad_reply, good)
    result = answer_question("Stressors?", CHUNKS)
    assert len(calls) == 2
    assert result.claims[0].sources == [2]


def test_retry_tells_the_ai_what_was_wrong(monkeypatch):
    good = json.dumps({"status": "answered", "claims": [{"text": "Work stress.", "sources": [2]}]})
    calls = fake_ai(monkeypatch, '{"status": "no diagnosis assigned"}', good)
    answer_question("Diagnosis?", CHUNKS)
    assert "rejected" not in calls[0]
    assert "Your previous reply was rejected: status:" in calls[1]


def test_two_bad_replies_raise_an_error(monkeypatch):
    fake_ai(monkeypatch, "not json", "still not json")
    with pytest.raises(AIFormatError):
        answer_question("Stressors?", CHUNKS)


def test_ai_cannot_set_removed_claims_itself(monkeypatch):
    fake_ai(monkeypatch, json.dumps({
        "status": "answered",
        "claims": [{"text": "Work stress.", "sources": [2]}],
        "removed_claims": 99,
    }))
    assert answer_question("Stressors?", CHUNKS).removed_claims == 0
