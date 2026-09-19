# RAG evaluation

**Owner:** QA (Joseph) with RAG/LLM (Talan, Ryann). See DESIGN.md section 11.

- `questions.example.jsonl` shows the format. Real question sets go in `questions.jsonl` (40–60 items).
- Each item names a patient in the demo dataset, a question, the gold source document(s), and whether the
  question is answerable. Include **unanswerable** questions and **cross-patient traps**.
- Metrics: retrieval recall@k, citation accuracy, answer correctness, refusal accuracy on unanswerable questions.
- Targets for "done": refusal accuracy >= 90%, every returned claim has a valid citation, isolation tests 100% green.

The runner script (`run_eval.py`) is not written yet.
