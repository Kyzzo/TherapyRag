"""All settings in one place. Values come from the .env file (see .env.example)."""

import os

from dotenv import load_dotenv

load_dotenv()  # looks for .env in this folder and parent folders

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://therarag:therarag@localhost:5432/therarag")

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_COLLECTION = "patient_chunks"

S3_ENDPOINT = os.getenv("S3_ENDPOINT", "http://localhost:9000")
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY", "therarag")
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY", "therarag-secret")
S3_BUCKET = os.getenv("S3_BUCKET", "therarag-documents")

# Sign-in is handled by Clerk. The publishable key is shared with the frontend (Vite reads VITE_* variables).
CLERK_PUBLISHABLE_KEY = os.getenv("VITE_CLERK_PUBLISHABLE_KEY", "")
CLERK_SECRET_KEY = os.getenv("CLERK_SECRET_KEY", "")

# The OpenAI SDK reads OPENAI_API_KEY from the environment by itself.
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")  # summaries and anything else
# Q&A uses a stronger model: in live checks gpt-4o-mini missed conflicts between records.
OPENAI_ANSWER_MODEL = os.getenv("OPENAI_ANSWER_MODEL", "gpt-4o")

# Chunks scoring below this (cosine similarity) are never sent to the AI.
# Tuned 2026-11-10 on the demo data: the CORRECT record scored as low as 0.127, while unanswerable
# questions' best matches scored 0.25-0.34. The ranges overlap, so the floor can't tell answerable
# from unanswerable (the AI's insufficient-evidence check still does that); it only drops the clearly
# unrelated tail (e.g. 0.045). Re-measure if the embedding model or chunk size changes.
RELEVANCE_FLOOR = float(os.getenv("RELEVANCE_FLOOR", "0.10"))

# Small, free embedding model that runs on your laptop. Produces vectors of length 384.
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_SIZE = 384

FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")

# Upload rules
ALLOWED_FILE_TYPES = {".pdf", ".docx", ".txt"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
