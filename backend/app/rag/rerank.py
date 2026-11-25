"""
Reranking: a second, more careful relevance check on the chunks vector search found.

Vector search compares the question's embedding with each chunk's embedding, which is fast but
rough: both were turned into vectors separately. A cross-encoder reads the question and a chunk
TOGETHER and scores how well the chunk answers it. That's too slow to run on every chunk, so:
  1. vector search finds the top RERANK_CANDIDATES chunks (cheap)
  2. the cross-encoder re-scores just those (about 0.1-0.5 s on a laptop CPU)
  3. the best `limit` are kept
The model is small (~90 MB), free, and runs locally; it downloads once on first use, like the
embedding model. Turn it off with RERANKER_ENABLED=false in .env.
"""

from sentence_transformers import CrossEncoder

from app import config

_model: CrossEncoder | None = None


def _get_model() -> CrossEncoder:
    global _model
    if _model is None:  # load only once, the first time it's needed
        _model = CrossEncoder(config.RERANKER_MODEL)
    return _model


def rerank(question: str, chunks: list[dict], limit: int) -> list[dict]:
    """The `limit` best chunks for this question, best first. Adds "rerank_score" to each kept chunk."""
    if len(chunks) <= 1:
        return chunks[:limit]
    scores = _get_model().predict([(question, chunk["text"]) for chunk in chunks])
    ranked = sorted(zip(chunks, scores), key=lambda pair: pair[1], reverse=True)
    return [{**chunk, "rerank_score": float(score)} for chunk, score in ranked[:limit]]
