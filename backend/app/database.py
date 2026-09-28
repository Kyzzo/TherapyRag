"""Connects to PostgreSQL. Other files use `get_db` to get a database session."""

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app import config

engine = create_engine(config.DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Every table in models.py inherits from this."""


def get_db():
    """Gives each API request its own database session, and closes it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
