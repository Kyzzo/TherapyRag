import pytest
from pydantic import ValidationError

from llm.schemas import AnswerObject, AnswerStatus


def test_answer_object_roundtrip():
    obj = AnswerObject.model_validate(
        {
            "status": "answered",
            "answer": "Diagnosed with GAD in March 2024.",
            "claims": [{"text": "Diagnosed with GAD in March 2024.", "sources": ["S2"]}],
        }
    )
    assert obj.status is AnswerStatus.ANSWERED
    assert obj.claims[0].sources == ["S2"]


def test_unknown_status_rejected():
    with pytest.raises(ValidationError):
        AnswerObject.model_validate({"status": "maybe"})
