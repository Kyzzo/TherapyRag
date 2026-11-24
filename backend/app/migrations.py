"""
Brings the database schema up to date on startup, using Alembic (backend/migrations/).

  - empty database            -> runs every migration (creates all tables)
  - database made before Alembic (by the old create_all) -> marked as already at the baseline
    ("stamped"), then any newer migrations run. Nothing is recreated or lost.
  - up-to-date database       -> nothing happens

Changed app/models.py? Add a migration (see backend/alembic.ini), don't edit the database by hand.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from app.database import engine

BACKEND = Path(__file__).resolve().parents[1]
BASELINE = "0001"  # the revision describing the schema create_all used to build


def alembic_config() -> Config:
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "migrations"))
    return cfg


def run_migrations() -> None:
    cfg = alembic_config()
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        tables = set(inspect(connection).get_table_names())
        if "therapists" in tables and "alembic_version" not in tables:
            command.stamp(cfg, BASELINE)  # built by create_all before migrations existed
        command.upgrade(cfg, "head")
