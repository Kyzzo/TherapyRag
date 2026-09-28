"""
RAG = Retrieval-Augmented Generation. Owner: RAG / Retrieval Engineer

Files in the order data flows through them:
  extract.py      -> pull plain text out of PDF / DOCX / TXT
  chunking.py     -> clean the text and cut it into small pieces
  embeddings.py   -> turn each piece into a vector (list of numbers)
  vector_store.py -> save vectors in Qdrant; search them (filtered by patient!)
  ingest.py       -> runs the steps above for one uploaded document
  retrieve.py     -> question -> most relevant pieces for ONE patient
"""
