"""Engine creation and migration helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event

from finance_core.config import Settings

_MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def make_engine(url: str) -> Engine:
    engine = create_engine(url)
    if engine.dialect.name == "sqlite":
        # SQLite ignores foreign keys unless asked, per connection.
        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_connection: Any, _record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def migrate_to_head(url: str) -> None:
    """Bring the database schema up to date. Safe to call on every start."""
    config = Config()  # built in code, so no alembic.ini file is needed
    config.set_main_option("script_location", str(_MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")


def open_database(settings: Settings) -> Engine:
    settings.ensure_dirs()
    migrate_to_head(settings.db_url)
    return make_engine(settings.db_url)
