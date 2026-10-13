"""
Step 2 of ingestion: clean the text and split it into chunks.

Why chunks? The AI works best with small, focused pieces of text, and search is
more precise when each piece is about one thing.

We count WORDS here to keep things simple. 1 token is about 0.75 words, so
450 words is about 600 tokens (inside the recommended 500-800 token range).
TODO (RAG, Week 5): try different sizes and compare with the evaluation questions.
"""

import re

CHUNK_WORDS = 450
OVERLAP_WORDS = 50  # repeated between neighboring chunks so ideas aren't cut in half


def clean_text(text: str) -> str:
    """Collapse extra spaces, tabs, and blank lines into single spaces."""
    return re.sub(r"\s+", " ", text).strip()


def split_into_chunks(text: str, chunk_words: int = CHUNK_WORDS, overlap_words: int = OVERLAP_WORDS) -> list[str]:
    words = clean_text(text).split()
    chunks = []
    start = 0
    while start < len(words):
        chunks.append(" ".join(words[start : start + chunk_words]))
        if start + chunk_words >= len(words):
            break  # that was the last piece
        start += chunk_words - overlap_words
    return chunks


def build_chunks(pages: list[tuple[int, str]], metadata: dict) -> tuple[list[str], list[dict]]:
    """
    Splits every page of ONE document into chunks.
    Returns (chunk texts, payloads). Each payload = the document's metadata + page_number, chunk_index, text.
    """
    texts: list[str] = []
    payloads: list[dict] = []
    for page_number, page_text in pages:
        for chunk in split_into_chunks(page_text):
            payloads.append({**metadata, "page_number": page_number, "chunk_index": len(texts), "text": chunk})
            texts.append(chunk)
    return texts, payloads
