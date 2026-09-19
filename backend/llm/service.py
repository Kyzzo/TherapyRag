"""Q&A and summary services. OWNER: LLM (Talan: prompts/summaries; Ryann: validation).

answer_question flow (DESIGN.md 9.3):
  1. rag.retrieval.retrieve(patient_id, question); no chunks -> INSUFFICIENT_EVIDENCE, no LLM call
  2. build prompt from prompts/qa_v1.md with numbered sources [S1]..[Sk]
  3. llm.client.complete(...)  -> parse JSON into AnswerObject (one retry on bad JSON)
  4. validate: every claim cites >=1 source, and every cited S# was in this request's retrieved set;
     drop/flag uncited claims; nothing left -> INSUFFICIENT_EVIDENCE
  5. resolve S# -> Citation objects for the UI
"""

from uuid import UUID

from llm.schemas import AnswerObject


def answer_question(patient_id: UUID, question: str) -> AnswerObject:
    raise NotImplementedError("Q&A not implemented yet")
