"""Import a statement file into the raw layer.

Guarantees, in order of importance:
  1. Nothing is written unless the statement passes verification (balance chain).
  2. The import is atomic: all new rows and the batch record commit together, or
     nothing does.
  3. It is idempotent: the same file, or an overlapping one, never creates
     duplicate rows.
  4. The original file is kept byte-for-byte, read-only, named by its SHA-256.
  5. `dry_run` computes exactly what would happen and writes nothing at all.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from finance_core.config import Settings
from finance_core.ingest.checks import verify_statement
from finance_core.ingest.dedup import dedup_keys
from finance_core.ingest.parsers import detect_parser
from finance_core.storage.models import Account, ImportBatch, RawTransaction

_CHUNK = 500  # keep SQL "IN (...)" lists comfortably under SQLite's variable limit


class ImportRefused(Exception):
    """The import was stopped on purpose; nothing was written.

    `problems` hold line numbers and totals only, never statement contents.
    """

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = list(problems)


@dataclass(frozen=True)
class ImportResult:
    status: Literal["imported", "already_imported", "dry_run"]
    file_sha256: str
    rows_in_file: int
    inserted: int
    duplicates: int
    batch_id: int | None


def store_raw_file(raw_dir: Path, sha256: str, data: bytes) -> Path:
    """Keep an immutable copy of the original file, named by its content hash."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    dest = raw_dir / f"{sha256}.csv"
    if dest.exists():
        return dest  # same content already stored; never overwrite
    tmp = dest.with_suffix(".tmp")
    tmp.write_bytes(data)
    os.chmod(tmp, 0o444)  # read-only
    tmp.replace(dest)
    return dest


def _known_keys(session: Session, account_id: int, keys: Sequence[str]) -> set[str]:
    found: set[str] = set()
    for start in range(0, len(keys), _CHUNK):
        chunk = list(keys[start : start + _CHUNK])
        found.update(
            session.scalars(
                select(RawTransaction.dedup_key).where(
                    RawTransaction.account_id == account_id,
                    RawTransaction.dedup_key.in_(chunk),
                )
            )
        )
    return found


def import_statement(
    engine: Engine,
    settings: Settings,
    path: Path,
    account_label: str,
    *,
    dry_run: bool = False,
) -> ImportResult:
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()

    with Session(engine) as session:
        account = session.scalar(select(Account).where(Account.label == account_label))
        if account is None:
            raise ImportRefused([f"unknown account '{account_label}' (create it first)"])

        already = session.scalar(
            select(ImportBatch).where(
                ImportBatch.account_id == account.id, ImportBatch.file_sha256 == sha
            )
        )
        if already is not None:
            return ImportResult("already_imported", sha, already.row_count, 0, 0, already.id)

        parser = detect_parser(path)
        statement = parser.parse(path)
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ImportRefused(["the file changed while it was being imported"])
        problems = verify_statement(statement)
        if problems:
            raise ImportRefused(problems)

        keys = dedup_keys(account.id, statement.rows)
        known = _known_keys(session, account.id, keys)
        fresh = [
            (row, key) for row, key in zip(statement.rows, keys, strict=True) if key not in known
        ]
        duplicates = len(keys) - len(fresh)

        if dry_run:
            return ImportResult("dry_run", sha, len(keys), len(fresh), duplicates, None)

        # Order matters: store the original file first. It is content-addressed, so
        # an orphan copy after a failed commit is harmless, whereas a committed
        # batch with no stored original would break traceability.
        store_raw_file(settings.raw_dir, sha, data)

        batch = ImportBatch(
            account_id=account.id,
            file_sha256=sha,
            original_filename=path.name,
            parser_name=parser.name,
            parser_version=parser.version,
            row_count=len(keys),
            inserted_count=len(fresh),
            duplicate_count=duplicates,
        )
        session.add(batch)
        session.flush()  # assigns batch.id so the rows below can point at it
        session.add_all(
            RawTransaction(
                batch_id=batch.id,
                account_id=account.id,
                row_number=row.row_number,
                raw_json=row.model_dump_json(),
                dedup_key=key,
            )
            for row, key in fresh
        )
        session.commit()  # one atomic commit for the batch and all of its rows
        return ImportResult("imported", sha, len(keys), len(fresh), duplicates, batch.id)
