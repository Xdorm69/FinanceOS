from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect, text
from sqlalchemy.exc import DatabaseError

from finance_core.storage.db import make_engine, migrate_to_head
from finance_core.storage.models import Base


@pytest.fixture
def url(tmp_path: Path) -> str:
    return f"sqlite:///{tmp_path / 'test.db'}"


def test_migration_creates_expected_tables(url: str) -> None:
    migrate_to_head(url)
    tables = set(inspect(make_engine(url)).get_table_names())
    assert {"accounts", "import_batches", "raw_transactions"} <= tables


def test_migrating_twice_is_safe(url: str) -> None:
    migrate_to_head(url)
    migrate_to_head(url)


def test_migration_and_models_do_not_drift(url: str) -> None:
    """If someone edits models.py without adding a migration, this fails."""
    migrate_to_head(url)
    with make_engine(url).connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []


def _insert_batch_and_row(url: str) -> None:
    engine = make_engine(url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO accounts (label, bank, account_type, currency, created_at) "
                "VALUES ('a', 'b', 'savings', 'INR', '2026-01-01')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO import_batches (account_id, file_sha256, original_filename, "
                "parser_name, parser_version, row_count, inserted_count, duplicate_count, "
                "imported_at) VALUES (1, 'x', 'f.csv', 'p', '1', 1, 1, 0, '2026-01-01')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO raw_transactions (batch_id, account_id, row_number, raw_json, "
                "dedup_key, created_at) VALUES (1, 1, 1, '{}', 'k', '2026-01-01')"
            )
        )


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE raw_transactions SET raw_json = 'tampered'",
        "DELETE FROM raw_transactions",
        "UPDATE import_batches SET row_count = 999",
        "DELETE FROM import_batches",
    ],
)
def test_raw_tables_are_insert_only(url: str, statement: str) -> None:
    migrate_to_head(url)
    _insert_batch_and_row(url)
    with pytest.raises(DatabaseError, match="insert-only"), make_engine(url).begin() as conn:
        conn.execute(text(statement))
