from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import admin, ai, auth, documents, health, patients, portal, sessions

API_PREFIX = "/api/v1"

app = FastAPI(
    title="TherapyRag API",
    version="0.1.0",
    description="Therapist patient-management system with patient-scoped RAG. "
    "This OpenAPI spec is the frontend/backend contract (DESIGN.md section 7).",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (health, auth, patients, sessions, documents, ai, portal, admin):
    app.include_router(router.router, prefix=API_PREFIX)
