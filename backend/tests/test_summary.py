"""Sectioned overview + session summaries. The AI is faked, so no API key is needed."""

import json

import pytest

from app.llm import citations
from app.llm.citations import AIFormatError
from app.llm.prompts import (
    INSUFFICIENT_EVIDENCE,
    OVERVIEW_PROMPT_VERSION,
    OVERVIEW_SECTIONS,
    OVERVIEW_SYSTEM_PROMPT,
    SESSION_SECTIONS,
    SESSION_SUMMARY_SYSTEM_PROMPT,
)
from app.llm.summary import generate_patient_overview, generate_session_summary

CHUNKS = [
    {"document_type": "diagnosis_record", "date": "2026-08-30", "file_name": "dx.txt", "text": "Generalized Anxiety Disorder diagnosed today."},
    {"document_type": "session_transcript", "date": "2026-09-05", "file_name": "s1.txt", "text": "Patient reports increased work stress this week."},
]
E1 = {"source": 1, "quote": "Generalized Anxiety Disorder diagnosed"}
E2 = {"source": 2, "quote": "increased work stress this week"}


def fake_ai(monkeypatch, *replies: dict | str) -> list[str]:
    calls: list[str] = []
    queue = [r if isinstance(r, str) else json.dumps(r) for r in replies]

    def fake_ask_llm_json(system_prompt: str, user_message: str, **kwargs) -> str:
        calls.append(user_message)
        return queue.pop(0)

    monkeypatch.setattr(citations, "ask_llm_json", fake_ask_llm_json)
    return calls


def test_overview_has_every_section_in_a_fixed_order(monkeypatch):
    # The AI sends sections out of order, skips some, and invents one.
    fake_ai(monkeypatch, {"sections": {
        "diagnoses": [{"text": "GAD on record.", "evidence": [E1]}],
        "background": [{"text": "Works in software.", "evidence": [E2]}],
        "made_up_section": [{"text": "Should not appear.", "evidence": [E1]}],
    }})
    summary = generate_patient_overview(CHUNKS)
    assert [s.key for s in summary.sections] == list(OVERVIEW_SECTIONS)
    assert summary.sections[0].claims[0].text == "Works in software."
    assert summary.sections[1].claims == []  # recurring_themes was skipped -> empty, not invented
    assert "Should not appear." not in summary.text


def test_summary_claims_go_through_the_attribution_check(monkeypatch):
    fake_ai(monkeypatch, {"sections": {
        "background": [{"text": "Real.", "evidence": [E1]}, {"text": "Invented.", "evidence": [{"source": 1, "quote": "no diagnosis was assigned"}]}],
        "open_questions": [{"text": "No source at all.", "evidence": []}],
    }})
    summary = generate_patient_overview(CHUNKS)
    assert [c.text for c in summary.sections[0].claims] == ["Real."]
    assert summary.sections[-1].claims == []
    assert summary.removed_claims == 2


def test_empty_sections_say_insufficient_evidence_in_text(monkeypatch):
    fake_ai(monkeypatch, {"sections": {"topics": [{"text": "Discussed work stress.", "evidence": [E2]}]}})
    summary = generate_session_summary(CHUNKS)
    assert [s.key for s in summary.sections] == list(SESSION_SECTIONS)
    assert summary.text == (
        "Topics discussed\n- Discussed work stress.[2]\n\n"
        f"Progress and changes\n{INSUFFICIENT_EVIDENCE}\n\n"
        f"Plan and homework\n{INSUFFICIENT_EVIDENCE}"
    )


def test_no_chunks_means_no_ai_call_and_empty_sections(monkeypatch):
    calls = fake_ai(monkeypatch)
    summary = generate_patient_overview([])
    assert calls == []
    assert all(section.claims == [] for section in summary.sections)


def test_sources_are_numbered_in_the_order_given(monkeypatch):
    """[1] must be chunks[0]: the router numbers the source list the same way."""
    calls = fake_ai(monkeypatch, {"sections": {}})
    newest_first = list(reversed(CHUNKS))
    generate_patient_overview(newest_first)
    assert calls[0].index('number="1"') < calls[0].index("s1.txt") < calls[0].index('number="2"')


def test_summary_prompts_do_not_invite_mentioning_injected_instructions():
    for prompt in (OVERVIEW_SYSTEM_PROMPT, SESSION_SUMMARY_SYSTEM_PROMPT):
        assert "do not mention them" in prompt
        assert "You may add one claim saying the record contains unusual instructions" not in prompt


def test_error_description_never_contains_the_replys_text(monkeypatch):
    """Seen live: the AI used claim sentences as JSON keys. Error messages can be logged, so no patient text."""
    bad = json.dumps({"sections": {"The patient reported nightly wine use.": "oops"}})
    calls = fake_ai(monkeypatch, bad, bad)
    with pytest.raises(AIFormatError) as error:
        generate_session_summary(CHUNKS)
    assert "wine" not in str(error.value)
    assert "wine" not in calls[1].split("Your previous reply was rejected:")[1]
    assert "sections.<key>" in str(error.value)


def test_bad_summary_reply_is_retried_then_raises(monkeypatch):
    fake_ai(monkeypatch, '{"sections": "not a dict"}', "not json")
    with pytest.raises(AIFormatError):
        generate_session_summary(CHUNKS)


def test_summary_records_prompt_version_and_model(monkeypatch):
    fake_ai(monkeypatch, {"sections": {}})
    summary = generate_patient_overview(CHUNKS)
    assert summary.prompt_version == OVERVIEW_PROMPT_VERSION
    assert summary.model


def test_summary_survives_a_save_and_load_round_trip(monkeypatch):
    """The router saves summaries as JSON and loads them back later."""
    from app.llm.summary import Summary
    fake_ai(monkeypatch, {"sections": {"background": [{"text": "Real.", "evidence": [E1]}]}})
    summary = generate_patient_overview(CHUNKS)
    loaded = Summary.model_validate_json(summary.model_dump_json())
    assert loaded.text == summary.text
    assert loaded.sections[0].claims[0].evidence[0].quote == E1["quote"]


def test_one_malformed_claim_is_dropped_not_the_whole_summary(monkeypatch):
    """Seen live: one claim came back without "text", and the whole overview was lost."""
    fake_ai(monkeypatch, {"sections": {"background": [
        {"evidence": [E1]},  # no text
        {"text": "Real.", "evidence": [E1]},
        "just a string",
    ]}})
    summary = generate_patient_overview(CHUNKS)
    assert [c.text for c in summary.sections[0].claims] == ["Real."]
    assert summary.removed_claims == 2
