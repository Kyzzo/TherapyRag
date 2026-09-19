"""Auth. OWNER: Backend. Argon2 hashes, HttpOnly SameSite=Lax cookie sessions (DESIGN.md 5, 10)."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.routers import not_implemented

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/login")
def login(body: LoginRequest):
    not_implemented()


@router.post("/logout")
def logout():
    not_implemented()


@router.get("/me")
def me():
    not_implemented()
