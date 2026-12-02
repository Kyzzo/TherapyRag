"""Structured answers + the source attribution check. The AI is faked, so no API key is needed."""

import json

import pytest

from app.llm import citations
from app.llm.answer import AIReply, AnswerStatus, answer_question, check_source_attribution
from app.llm.citations import AIFormatError, quote_is_in
from app.llm.prompts import ANSWER_PROMPT_VERSION, INSUFFICIENT_EVIDENCE, OUT_OF_SCOPE_MESSAGE, prompt_version

CHUNKS = [
    {"document_type": "diagnosis_record", "date": "2026-09-01", "file_name": "dx.txt",
     "text": "Symptoms are consistent with Generalized Anxiety Disorder. No current medications."},
    {"document_type": "session_note", "date": "2026-09-12", "file_name": "s1.txt",
     "text": "Patient reports increased work stress due to the deadline change."},
]
GAD = {"source": 1, "quote": "consistent with Generalized Anxiety Disorder"}
STRESS = {"source": 2, "quote": "increased work stress due to"}


def fake_ai(monkeypatch, *replies: str) -> list[str]:
    """Make the AI return these replies in order. Returns a list that records each call."""
    calls: list[str] = []
    queue = list(replies)

    def fake_ask_llm_json(system_prompt: str, user_message: str, **kwargs) -> str:
        calls.append(user_message)
        return queue.pop(0)

    monkeypatch.setattr(citations, "ask_llm_json", fake_ask_llm_json)
    return calls


def reply(status="answered", claims=(), **extra) -> AIReply:
    return AIReply.model_validate({"status": status, "claims": list(claims), **extra})


def claim(text, *evidence):
    return {"text": text, "evidence": list(evidence)}


# ---------- Quote matching ----------

@pytest.mark.parametrize("quote", [
    "consistent with Generalized Anxiety Disorder",
    "CONSISTENT   with generalized anxiety disorder.",  # case, spacing, trailing punctuation don't matter
    "Symptoms are consistent ... No current medications",  # pieces joined by "..." must appear in order
])
def test_quote_found(quote):
    assert quote_is_in(quote, CHUNKS[0]["text"])


@pytest.mark.parametrize("quote", [
    "diagnosed with bipolar disorder",  # not in the source
    "Anxiety Disorder",  # too short to prove anything (under 3 words)
    "No current medications ... Symptoms are consistent",  # right words, wrong order
    "",
])
def test_quote_not_found(quote):
    assert not quote_is_in(quote, CHUNKS[0]["text"])


def test_curly_quotes_and_dashes_match_straight_ones():
    assert quote_is_in("the patient’s sister — Maya", "We talked about the patient's sister - Maya today.")


# ---------- Source attribution check ----------

def test_verified_claims_are_kept_with_their_quotes():
    result = check_source_attribution(reply(claims=[claim("Diagnosed with GAD.", GAD)]), CHUNKS)
    assert result.status is AnswerStatus.ANSWERED
    assert result.claims[0].sources == [1]
    assert result.claims[0].evidence[0].quote == GAD["quote"]
    assert result.removed_claims == 0


def test_real_source_that_does_not_say_it_is_rejected():
    """The gap this closes: citing a real source number that doesn't support the claim."""
    wrong = {"source": 2, "quote": "consistent with Generalized Anxiety Disorder"}  # that's in source 1, not 2
    result = check_source_attribution(reply(claims=[claim("Diagnosed with GAD.", wrong)]), CHUNKS)
    assert result.status is AnswerStatus.INSUFFICIENT_EVIDENCE
    assert result.removed_claims == 1


def test_only_verified_citations_stay_on_a_claim():
    bad = {"source": 2, "quote": "nothing like this appears"}
    result = check_source_attribution(reply(claims=[claim("Diagnosed with GAD.", GAD, bad)]), CHUNKS)
    assert result.claims[0].sources == [1]


@pytest.mark.parametrize("evidence", [[], [{"source": 9, "quote": "increased work stress due to"}], [{"source": 2}]])
def test_claim_without_verified_evidence_is_dropped(evidence):
    claims = [claim("Diagnosed with GAD.", GAD), {"text": "Made-up fact.", "evidence": evidence}]
    result = check_source_attribution(reply(claims=claims), CHUNKS)
    assert [c.text for c in result.claims] == ["Diagnosed with GAD."]
    assert result.removed_claims == 1


def test_markers_in_text_are_removed_and_do_not_count_as_citations():
    result = check_source_attribution(reply(claims=[claim("Diagnosed with GAD [1].", GAD), claim("Other [2].")]), CHUNKS)
    assert [c.text for c in result.claims] == ["Diagnosed with GAD."]


def test_duplicate_citations_of_one_source_are_merged():
    result = check_source_attribution(reply(claims=[claim("Fact.", STRESS, STRESS, GAD)]), CHUNKS)
    assert result.claims[0].sources == [1, 2]


def test_insufficient_evidence_ignores_any_claims():
    result = check_source_attribution(reply(status="insufficient_evidence", claims=[claim("Fact.", GAD)]), CHUNKS)
    assert result.claims == []
    assert result.text == INSUFFICIENT_EVIDENCE


def test_out_of_scope_uses_fixed_decline_and_keeps_verified_facts():
    claims = [claim("No current medications.", {"source": 1, "quote": "No current medications"}), claim("Start an SSRI.")]
    result = check_source_attribution(reply(status="out_of_scope", claims=claims), CHUNKS)
    assert result.status is AnswerStatus.OUT_OF_SCOPE
    assert result.text == f"{OUT_OF_SCOPE_MESSAGE}\n\nRelevant records:\nNo current medications.[1]"


def test_out_of_scope_with_no_valid_facts_is_still_a_decline():
    result = check_source_attribution(reply(status="out_of_scope"), CHUNKS)
    assert result.text == OUT_OF_SCOPE_MESSAGE


def test_answer_text_shows_each_claim_with_its_citations():
    claims = [claim("Diagnosed with GAD.", GAD), claim("Reports work stress.", GAD, STRESS)]
    result = check_source_attribution(reply(status="partial", claims=claims, missing_info="No sleep history."), CHUNKS)
    assert result.text == "Diagnosed with GAD.[1]\nReports work stress.[1][2]\n\nNot found in the records: No sleep history."


# ---------- Disagreements between records ----------

def test_disagreement_is_labelled_by_code_and_shown_first():
    both = claim("Dx record says GAD, but the session note says work stress.", GAD, STRESS)
    result = check_source_attribution(reply(claims=[claim("Diagnosed with GAD.", GAD)], disagreements=[both]), CHUNKS)
    assert result.text.splitlines() == [
        "Records disagree: Dx record says GAD, but the session note says work stress.[1][2]",
        "Diagnosed with GAD.[1]",
    ]


def test_label_written_by_the_ai_is_not_doubled():
    both = claim("records disagree - A versus B.", GAD, STRESS)
    result = check_source_attribution(reply(disagreements=[both]), CHUNKS)
    assert result.claims[0].text == "Records disagree: A versus B."


@pytest.mark.parametrize("evidence", [
    [GAD],  # only one record
    [GAD, {"source": 2, "quote": "nothing like this appears"}],  # second quote not verified
])
def test_disagreement_needs_two_verified_records(evidence):
    result = check_source_attribution(reply(claims=[claim("Diagnosed with GAD.", GAD)],
                                            disagreements=[claim("A versus B.", *evidence)]), CHUNKS)
    assert [c.text for c in result.claims] == ["Diagnosed with GAD."]
    assert result.removed_claims == 1


def test_two_chunks_of_the_same_file_cannot_disagree():
    same_file = [CHUNKS[0], {**CHUNKS[1], "file_name": "dx.txt"}]
    result = check_source_attribution(reply(disagreements=[claim("A versus B.", GAD, STRESS)]), same_file)
    assert result.status is AnswerStatus.INSUFFICIENT_EVIDENCE


def test_reply_without_disagreements_still_reads():
    assert AIReply.model_validate({"status": "answered"}).disagreements == []


# ---------- answer_question (structured output from the AI) ----------

def test_no_chunks_means_no_ai_call(monkeypatch):
    calls = fake_ai(monkeypatch)
    result = answer_question("Anything?", [])
    assert result.status is AnswerStatus.INSUFFICIENT_EVIDENCE
    assert result.model is None
    assert calls == []


def test_json_reply_becomes_a_checked_answer_with_version_and_model(monkeypatch):
    fake_ai(monkeypatch, json.dumps({
        "status": "answered",
        "claims": [claim("Diagnosed with GAD.", GAD), claim("Invented.", {"source": 1, "quote": "the patient has lupus"})],
        "suggested_followups": ["When did symptoms start?"],
    }))
    result = answer_question("Diagnosis?", CHUNKS)
    assert [c.text for c in result.claims] == ["Diagnosed with GAD."]
    assert result.removed_claims == 1
    assert result.suggested_followups == ["When did symptoms start?"]
    assert result.prompt_version == ANSWER_PROMPT_VERSION
    assert result.model


@pytest.mark.parametrize("bad_reply", ["not json", '{"claims": []}', '{"status": "maybe"}'])
def test_bad_reply_is_retried_once(monkeypatch, bad_reply):
    good = json.dumps({"status": "answered", "claims": [claim("Work stress.", STRESS)]})
    calls = fake_ai(monkeypatch, bad_reply, good)
    result = answer_question("Stressors?", CHUNKS)
    assert len(calls) == 2
    assert result.claims[0].sources == [2]


def test_retry_tells_the_ai_what_was_wrong(monkeypatch):
    good = json.dumps({"status": "answered", "claims": [claim("Work stress.", STRESS)]})
    calls = fake_ai(monkeypatch, '{"status": "no diagnosis assigned"}', good)
    answer_question("Diagnosis?", CHUNKS)
    assert "rejected" not in calls[0]
    assert "Your previous reply was rejected: status:" in calls[1]


def test_two_bad_replies_raise_an_error(monkeypatch):
    fake_ai(monkeypatch, "not json", "still not json")
    with pytest.raises(AIFormatError):
        answer_question("Stressors?", CHUNKS)


def test_ai_cannot_set_its_own_bookkeeping_fields(monkeypatch):
    fake_ai(monkeypatch, json.dumps({
        "status": "answered",
        "claims": [claim("Work stress.", STRESS)],
        "removed_claims": 99,
        "prompt_version": "fake",
    }))
    result = answer_question("Stressors?", CHUNKS)
    assert result.removed_claims == 0
    assert result.prompt_version == ANSWER_PROMPT_VERSION


# ---------- Prompt versions ----------

def test_prompt_version_changes_when_the_prompt_changes():
    assert prompt_version("qa", "prompt A") == prompt_version("qa", "prompt A")
    assert prompt_version("qa", "prompt A") != prompt_version("qa", "prompt B")
    assert ANSWER_PROMPT_VERSION.startswith("qa-")
