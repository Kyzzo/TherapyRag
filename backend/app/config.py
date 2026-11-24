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

# Any provider LiteLLM supports. The model name picks the provider ("gpt-4o-mini", "anthropic/claude-sonnet-4-5",
# "gemini/gemini-2.5-flash", "ollama/llama3.1"); LiteLLM reads that provider's key from .env by itself.
# The old OPENAI_* names still work so existing .env files don't break.
LLM_MODEL = os.getenv("LLM_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini"  # summaries and anything else
# Q&A uses a stronger model: in live checks gpt-4o-mini missed conflicts between records.
LLM_ANSWER_MODEL = os.getenv("LLM_ANSWER_MODEL") or os.getenv("OPENAI_ANSWER_MODEL") or "gpt-4o"
# Citation judge (app/llm/judge.py); empty = same as the answer model. A different model is a more independent check.
LLM_JUDGE_MODEL = os.getenv("LLM_JUDGE_MODEL") or os.getenv("OPENAI_JUDGE_MODEL") or ""
# Only for self-hosted or proxy servers (e.g. Ollama on another machine). Leave empty for normal providers.
LLM_API_BASE = os.getenv("LLM_API_BASE") or None

# Everything above is a DEFAULT: an admin can change provider, models, and key in the app (Admin page -> AI model).
#   litellm            -> any LiteLLM model name (see above); the provider's key comes from .env
#   openai_compatible  -> a server that speaks the OpenAI API at LLM_API_BASE, e.g. LM Studio
#                         http://localhost:1234/v1 or Ollama http://localhost:11434/v1
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "litellm")

# Encrypts API keys that admins save in the app. Generate one with:
#   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# Changing or losing it makes saved keys unreadable (admins re-enter them); .env keys are unaffected.
SETTINGS_ENCRYPTION_KEY = os.getenv("SETTINGS_ENCRYPTION_KEY", "")

# Reranker: after vector search finds RERANK_CANDIDATES chunks, a small local cross-encoder model
# re-scores each (question, chunk) pair and the best `limit` are kept. See app/rag/rerank.py.
RERANKER_ENABLED = os.getenv("RERANKER_ENABLED", "true").lower() == "true"  # retrieval eval: 27/35 off -> 35/35 on
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "cross-encoder/ms-marco-MiniLM-L-6-v2")  # or a local folder path (offline)
RERANK_CANDIDATES = int(os.getenv("RERANK_CANDIDATES", "30"))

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
