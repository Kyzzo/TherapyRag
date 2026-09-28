"""
Step 3 of ingestion: turn text into vectors (lists of numbers that capture meaning).

Texts with similar meaning get similar vectors. Example:
  "trouble sleeping"  -> [0.12, -0.40, ...]
  "insomnia"          -> [0.11, -0.38, ...]   <- close by!

We use a free model that runs locally. It downloads once (~90 MB) on first use.
"""

from sentence_transformers import SentenceTransformer

from app import config

_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:  # load only once, the first time it's needed
        _model = SentenceTransformer(config.EMBEDDING_MODEL)
    return _model


def embed_texts(texts: list[str]) -> list[list[float]]:
    return _get_model().encode(texts, normalize_embeddings=True).tolist()


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
