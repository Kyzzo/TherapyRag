"""Question -> the most relevant chunks for ONE patient."""

from app.rag.embeddings import embed_query
from app.rag.vector_store import search_patient_chunks


def find_relevant_chunks(question: str, patient_id: int, limit: int = 8) -> list[dict]:
    """
    Each returned chunk is a dict like:
      {"chunk_id", "score", "text", "patient_id", "document_id", "session_id",
       "file_name", "date", "document_type", "page_number", "chunk_index"}

    TODO (RAG, Week 6): date filtering ("past 6 sessions") and optional reranking.
    """
    return search_patient_chunks(embed_query(question), patient_id, limit)
