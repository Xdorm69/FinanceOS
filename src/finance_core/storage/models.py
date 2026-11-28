"""Database tables for the source layer (M1).

Only the *raw* layer exists so far. `import_batches` and `raw_transactions` are
insert-only (enforced by database triggers, see the 0001 migration): once a row
is written it can never be edited or deleted, which is what makes the raw layer
a trustworthy record. Later milestones add derived and decision tables.

Constraints are named explicitly so the Alembic migration and these models can be
compared automatically (see tests/unit/test_storage.py).
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (UniqueConstraint("label", name="uq_accounts_label"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(64))  # your own name for it, e.g. "main"
    bank: Mapped[str] = mapped_column(String(64))
    account_type: Mapped[str] = mapped_column(String(32), default="savings")
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class ImportBatch(Base):
    """One imported file. The (account, file hash) pair is unique, so importing
    the very same file twice is impossible, not merely discouraged."""

    __tablename__ = "import_batches"
    __table_args__ = (
        UniqueConstraint("account_id", "file_sha256", name="uq_import_batches_account_file"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    file_sha256: Mapped[str] = mapped_column(String(64))
    original_filename: Mapped[str] = mapped_column(String(255))
    parser_name: Mapped[str] = mapped_column(String(64))
    parser_version: Mapped[str] = mapped_column(String(16))
    row_count: Mapped[int]  # rows found in the file
    inserted_count: Mapped[int]  # rows that were new
    duplicate_count: Mapped[int]  # rows skipped because they were already stored
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)


class RawTransaction(Base):
    """A transaction line exactly as parsed. `raw_json` holds personal data, which
    is why the database file lives in the gitignored data directory."""

    __tablename__ = "raw_transactions"
    __table_args__ = (
        UniqueConstraint("account_id", "dedup_key", name="uq_raw_transactions_account_dedup"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[int] = mapped_column(ForeignKey("import_batches.id"))
    # Repeated from the batch so the uniqueness rule above can be enforced by the DB.
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    row_number: Mapped[int]
    raw_json: Mapped[str] = mapped_column(Text)
    dedup_key: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
