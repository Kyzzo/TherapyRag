"""Chunking (DESIGN.md 8.2). OWNER: RAG (Talan).

Split on section headings first, then pack paragraphs to ~400 tokens (max 600, ~60 overlap),
never mid-sentence. Documents under 600 tokens stay as one chunk.
"""

from rag.types import Chunk, ParsedSection

TARGET_TOKENS = 400
MAX_TOKENS = 600
OVERLAP_TOKENS = 60


def chunk_sections(sections: list[ParsedSection]) -> list[Chunk]:
    raise NotImplementedError("chunking not implemented yet")
