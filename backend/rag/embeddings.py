"""Embeddings. OWNER: RAG (Talan).

Default model BAAI/bge-small-en-v1.5 = 384 dims, matching vector(384) in the schema.
Changing the model means a new migration and re-embedding every chunk.
Import sentence_transformers lazily inside embed_texts().
"""

EMBEDDING_DIM = 384


def embed_texts(texts: list[str]) -> list[list[float]]:
    raise NotImplementedError("embeddings not implemented yet")
