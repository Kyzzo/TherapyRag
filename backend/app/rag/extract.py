"""Step 1 of ingestion: get plain text out of a file."""

import io
from pathlib import Path

import docx
from pypdf import PdfReader


def extract_text(file_bytes: bytes, file_name: str) -> list[tuple[int, str]]:
    """
    Returns a list of (page_number, text).
    PDFs keep real page numbers so citations can say "page 3".
    TXT and DOCX files have no pages, so everything is "page 1".
    """
    extension = Path(file_name).suffix.lower()

    if extension == ".txt":
        return [(1, file_bytes.decode("utf-8", errors="ignore"))]

    if extension == ".pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        return [(number, page.extract_text() or "") for number, page in enumerate(reader.pages, start=1)]

    if extension == ".docx":
        document = docx.Document(io.BytesIO(file_bytes))
        return [(1, "\n".join(paragraph.text for paragraph in document.paragraphs))]

    raise ValueError(f"Unsupported file type: {extension}")
