"""
Starts the backend server.

Run from the backend/ folder:   uvicorn app.main:app --reload
Then open:                      http://localhost:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config, storage
from app.migrations import run_migrations
from app.rag.ingest import recover_stuck_documents
from app.rag.vector_store import ensure_collection
from app.routers import admin, auth, chat, documents, notes, patients


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once when the server starts.
    if config.IS_PRODUCTION and (problems := config.problems_for_production()):
        raise RuntimeError("Refusing to start in production:\n  - " + "\n  - ".join(problems))
    run_migrations()                  # bring the database schema up to date (app/migrations.py)
    storage.ensure_bucket()           # create file-storage bucket if missing
    ensure_collection()               # create Qdrant collection and any missing indexes
    recover_stuck_documents()         # finish uploads a restart interrupted (app/rag/ingest.py)
    yield


# In production the interactive API docs are off (they list every endpoint to anyone who visits).
app = FastAPI(
    title="TheraRag API",
    lifespan=lifespan,
    docs_url=None if config.IS_PRODUCTION else "/docs",
    redoc_url=None,
    openapi_url=None if config.IS_PRODUCTION else "/openapi.json",
)

# Allow the React website (a different port) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_URL],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(patients.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.include_router(notes.router)
app.include_router(admin.router)


@app.get("/health")
def health_check():
    return {"status": "ok"}
