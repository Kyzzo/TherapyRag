"""
Starts the backend server.

Run from the backend/ folder:   uvicorn app.main:app --reload
Then open:                      http://localhost:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config, storage
from app.database import Base, engine
from app.rag.vector_store import ensure_collection
from app.routers import admin, auth, chat, documents, notes, patients


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once when the server starts.
    # Creates missing tables only. Changed a table? Run `docker compose down -v` and reseed.
    Base.metadata.create_all(engine)
    storage.ensure_bucket()           # create file-storage bucket if missing
    ensure_collection()               # create Qdrant collection if missing
    yield


app = FastAPI(title="TheraRag API", lifespan=lifespan)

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
