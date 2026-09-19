"""Document parsing: TXT, PDF, DOCX -> list[ParsedSection]. OWNER: RAG (Talan).

Preserve headings and page numbers. Import pypdf / python-docx lazily so API tests stay light.
Scanned-PDF OCR is a stretch goal; return an empty result and let ingestion mark the doc failed.
"""

from pathlib import Path

from rag.types import ParsedSection


def parse_document(path: Path, mime_type: str) -> list[ParsedSection]:
    raise NotImplementedError("parsing not implemented yet")
