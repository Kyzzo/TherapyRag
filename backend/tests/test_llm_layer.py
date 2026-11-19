"""Swappable models, JSON extraction, the citation judge, and the reranker. Everything AI is faked."""

import json

import httpx
import pytest
from openai import BadRequestError

from app import config
from app.llm import citations, client
from app.llm.answer import AnswerStatus, answer_question
from app.llm.citations import Claim, Evidence, extract_json
from app.llm.judge import apply_judge, judge_claims
from app.llm.settings import LLMSettings
from app.llm.summary import generate_session_summary
from app.rag import rerank as rerank_module
from app.rag import retrieve

CHUNKS = [
    {"document_type": "session_transcript", "date": "2026-09-05", "file_name": "s1.txt",
     "text": "Patient reports increased work stress this week. Homework: set a 10 p.m. work cutoff."},
    {"document_type": "diagnosis_record", "date": "2026-08-30", "file_name": "dx.txt",
     "text": "Symptoms are consistent with Generalized Anxiety Disorder. No current medications."},
]
STRESS = {"source": 1, "quote": "increased work stress this week"}
GAD = {"source": 2, "quote": "consistent with Generalized Anxiety Disorder"}
LOCAL = LLMSettings(provider="openai_compatible", base_url="http://localhost:11434/v1", answer_model="llama3.1",
                    summary_model="llama3.2", judge_model="qwen2.5", api_key=None)


def fake_ai(monkeypatch, handler):
    """handler(system_prompt, user_message, purpose) -> reply text. Records every call."""
    calls = []

    def fake(system_prompt, user_message, *, llm=None, purpose="answer"):
        calls.append({"purpose": purpose, "llm": llm, "user": user_message})
        return handler(system_prompt, user_message, purpose)

    monkeypatch.setattr(citations, "ask_llm_json", fake)
    return calls


# ---------- Choosing the model ----------

def test_each_purpose_uses_its_own_model_on_the_configured_server():
    for purpose, name in [("answer", "llama3.1"), ("summary", "llama3.2"), ("judge", "qwen2.5")]:
        model = client._model_for(LOCAL, purpose)
        assert model.model == name
        assert str(model.client.base_url).startswith("http://localhost:11434/v1")


def test_openai_provider_uses_openai_servers():
    model = client._model_for(LLMSettings("openai", "gpt-4o", "gpt-4o-mini", "gpt-4o", api_key="sk-x"), "answer")
    assert "api.openai.com" in str(model.client.base_url)


def test_bad_provider_settings_raise_clear_errors():
    with pytest.raises(ValueError, match="base URL"):
        client._model_for(LLMSettings("openai_compatible", "m", "m", "m"), "answer")
    with pytest.raises(ValueError, match="Unknown AI provider"):
        client._model_for(LLMSettings("made-up", "m", "m", "m"), "answer")


def test_servers_without_json_mode_are_retried_without_it(monkeypatch):
    model = client.OpenAICompatibleModel("llama3.1", None, "http://localhost:11434/v1")
    sent = []

    class FakeCompletions:
        def create(self, **kwargs):
            sent.append(kwargs)
            if "response_format" in kwargs:
                response = httpx.Response(400, request=httpx.Request("POST", "http://localhost"))
                raise BadRequestError("response_format is not supported", response=response, body=None)
            message = type("M", (), {"content": '{"ok": true}'})
            return type("R", (), {"choices": [type("C", (), {"message": message})]})

    monkeypatch.setattr(model, "client", type("Client", (), {"chat": type("Chat", (), {"completions": FakeCompletions()})})())
    assert model.complete_json("system", "user") == '{"ok": true}'
    assert "response_format" in sent[0] and "response_format" not in sent[1]


@pytest.mark.parametrize("raw", [
    '{"status": "answered"}',
    '```json\n{"status": "answered"}\n```',
    'Sure! Here is the JSON:\n{"status": "answered"}\nHope that helps.',
])
def test_extract_json_handles_what_local_models_send(raw):
    assert json.loads(extract_json(raw)) == {"status": "answered"}


def test_settings_reach_the_model_call(monkeypatch):
    calls = fake_ai(monkeypatch, lambda s, u, p: json.dumps({"status": "answered", "claims": [
        {"text": "Work stress increased.", "evidence": [STRESS]}]}))
    answer = answer_question("Stressors?", CHUNKS, LOCAL)
    assert calls[0]["llm"] is LOCAL and calls[0]["purpose"] == "answer"
    assert answer.model == "llama3.1"


# ---------- Citation judge ----------

def claims(*items) -> list[Claim]:
    return [Claim(text=t, evidence=[Evidence(**e) for e in ev]) for t, ev in items]


def test_judge_sees_each_claim_with_its_cited_sources_only(monkeypatch):
    calls = fake_ai(monkeypatch, lambda s, u, p: json.dumps({"verdicts": [
        {"claim": 1, "verdict": "supported"}, {"claim": 2, "verdict": "unsupported", "reason": "not stated"}]}))
    verdicts = judge_claims(claims(("Work stress.", [STRESS]), ("Diagnosed with GAD.", [GAD])), CHUNKS, LOCAL)
    assert [v.verdict for v in verdicts] == ["supported", "unsupported"]
    assert calls[0]["purpose"] == "judge"
    claim_1 = calls[0]["user"].split("Claim 2:")[0]
    assert "work stress this week" in claim_1 and "Generalized Anxiety" not in claim_1  # only claim 1's source


def test_claims_the_judge_skips_count_as_unsupported(monkeypatch):
    fake_ai(monkeypatch, lambda s, u, p: json.dumps({"verdicts": [{"claim": 1, "verdict": "supported"}]}))
    verdicts = judge_claims(claims(("A.", [STRESS]), ("B.", [GAD])), CHUNKS, LOCAL)
    assert [v.verdict for v in verdicts] == ["supported", "unsupported"]


def test_apply_judge_removes_unsupported_keeps_partial(monkeypatch):
    fake_ai(monkeypatch, lambda s, u, p: json.dumps({"verdicts": [
        {"claim": 1, "verdict": "supported"}, {"claim": 2, "verdict": "partial"}, {"claim": 3, "verdict": "unsupported"}]}))
    kept, verdicts, judged = apply_judge(claims(("A.", [STRESS]), ("B.", [GAD]), ("C.", [GAD])), CHUNKS, LOCAL)
    assert [c.text for c in kept] == ["A.", "B."]
    assert judged is True


def test_if_the_judge_fails_nothing_is_removed(monkeypatch):
    fake_ai(monkeypatch, lambda s, u, p: "not json at all")
    original = claims(("A.", [STRESS]))
    kept, verdicts, judged = apply_judge(original, CHUNKS, LOCAL)
    assert kept == original and verdicts == [] and judged is False


def test_live_judge_on_answers(monkeypatch):
    def handler(system, user, purpose):
        if purpose == "judge":
            return json.dumps({"verdicts": [{"claim": 1, "verdict": "supported"}, {"claim": 2, "verdict": "unsupported"}]})
        return json.dumps({"status": "answered", "claims": [
            {"text": "Work stress increased.", "evidence": [STRESS]},
            {"text": "The patient was hospitalized.", "evidence": [GAD]}]})  # real quote, unfaithful claim

    fake_ai(monkeypatch, handler)
    answer = answer_question("Stressors?", CHUNKS, LLMSettings(**{**LOCAL.__dict__, "judge_live": True}))
    assert [c.text for c in answer.claims] == ["Work stress increased."]
    assert answer.judged and answer.removed_by_judge == 1
    assert [v.verdict for v in answer.judge_verdicts] == ["supported", "unsupported"]


def test_judge_off_means_no_judge_call(monkeypatch):
    calls = fake_ai(monkeypatch, lambda s, u, p: json.dumps({"status": "answered", "claims": [
        {"text": "Work stress increased.", "evidence": [STRESS]}]}))
    answer = answer_question("Stressors?", CHUNKS, LOCAL)
    assert [c["purpose"] for c in calls] == ["answer"]
    assert answer.judged is False


def test_judge_rejecting_everything_means_insufficient_evidence(monkeypatch):
    def handler(system, user, purpose):
        if purpose == "judge":
            return json.dumps({"verdicts": [{"claim": 1, "verdict": "unsupported"}]})
        return json.dumps({"status": "answered", "claims": [{"text": "Invented.", "evidence": [STRESS]}]})

    fake_ai(monkeypatch, handler)
    answer = answer_question("Q?", CHUNKS, LLMSettings(**{**LOCAL.__dict__, "judge_live": True}))
    assert answer.status is AnswerStatus.INSUFFICIENT_EVIDENCE


def test_live_judge_on_summaries_removes_claims_from_the_right_section(monkeypatch):
    def handler(system, user, purpose):
        if purpose == "judge":
            return json.dumps({"verdicts": [{"claim": 1, "verdict": "supported"}, {"claim": 2, "verdict": "unsupported"}]})
        return json.dumps({"sections": {"topics": [{"text": "Work stress.", "evidence": [STRESS]}],
                                        "plan": [{"text": "Started medication.", "evidence": [GAD]}]}})

    fake_ai(monkeypatch, handler)
    summary = generate_session_summary(CHUNKS, LLMSettings(**{**LOCAL.__dict__, "judge_live": True}))
    by_key = {s.key: [c.text for c in s.claims] for s in summary.sections}
    assert by_key == {"topics": ["Work stress."], "progress": [], "plan": []}
    assert summary.removed_by_judge == 1


# ---------- Reranker ----------

class FakeCrossEncoder:
    """Scores a chunk by how many question words it contains."""

    def predict(self, pairs):
        return [sum(word in text.lower() for word in question.lower().split()) for question, text in pairs]


def test_rerank_orders_by_cross_encoder_score(monkeypatch):
    monkeypatch.setattr(rerank_module, "_model", FakeCrossEncoder())
    chunks = [{"text": "nothing relevant"}, {"text": "work stress and sleep"}, {"text": "work only"}]
    ranked = rerank_module.rerank("work stress", chunks, limit=2)
    assert [c["text"] for c in ranked] == ["work stress and sleep", "work only"]
    assert ranked[0]["rerank_score"] == 2.0


def test_retrieval_fetches_candidates_then_reranks(monkeypatch):
    monkeypatch.setattr(config, "RERANKER_ENABLED", True)
    monkeypatch.setattr(config, "RERANK_CANDIDATES", 30)
    monkeypatch.setattr(retrieve, "embed_query", lambda q: [0.0])
    asked = {}

    def fake_search(vector, patient_id, limit, **kwargs):
        asked["limit"] = limit
        return [{"text": f"chunk {i}", "score": 0.5} for i in range(limit)]

    monkeypatch.setattr(retrieve, "search_patient_chunks", fake_search)
    monkeypatch.setattr(retrieve, "rerank", lambda q, chunks, limit: chunks[::-1][:limit])
    result = retrieve.find_relevant_chunks("q", patient_id=1, limit=8)
    assert asked["limit"] == 30  # wide net first
    assert len(result) == 8 and result[0]["text"] == "chunk 29"  # reranker's order wins

    result = retrieve.find_relevant_chunks("q", patient_id=1, limit=8, rerank_results=False)
    assert asked["limit"] == 8 and result[0]["text"] == "chunk 0"
