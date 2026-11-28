import os
import stat
from pathlib import Path

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from finance_core.config import Settings
from finance_core.ingest.importer import ImportRefused, import_statement
from finance_core.ingest.parsers.base import ParseError
from finance_core.storage.db import open_database
from finance_core.storage.models import Account, ImportBatch, RawTransaction
from tests.helpers import write_statement

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_au_statement.csv"


@pytest.fixture
def env(tmp_path: Path) -> tuple[Settings, Engine]:
    settings = Settings(data_dir=tmp_path / "data")
    engine = open_database(settings)
    with Session(engine) as session:
        session.add_all([Account(label="main", bank="AU"), Account(label="other", bank="AU")])
        session.commit()
    return settings, engine


def _count(engine: Engine, model: type[RawTransaction] | type[ImportBatch]) -> int:
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(model)) or 0


def test_first_import_stores_rows_batch_and_original_file(env: tuple[Settings, Engine]) -> None:
    settings, engine = env
    result = import_statement(engine, settings, FIXTURE, "main")
    assert (result.status, result.inserted, result.duplicates) == ("imported", 5, 0)
    assert _count(engine, RawTransaction) == 5
    assert _count(engine, ImportBatch) == 1
    stored = settings.raw_dir / f"{result.file_sha256}.csv"
    assert stored.read_bytes() == FIXTURE.read_bytes()  # byte-for-byte copy
    assert not os.access(stored, os.W_OK) or not (stored.stat().st_mode & stat.S_IWUSR)


def test_reimporting_the_same_file_changes_nothing(env: tuple[Settings, Engine]) -> None:
    settings, engine = env
    import_statement(engine, settings, FIXTURE, "main")
    again = import_statement(engine, settings, FIXTURE, "main")
    assert again.status == "already_imported"
    assert (_count(engine, RawTransaction), _count(engine, ImportBatch)) == (5, 1)


def test_overlapping_statement_adds_only_new_rows(
    env: tuple[Settings, Engine], tmp_path: Path
) -> None:
    settings, engine = env
    import_statement(engine, settings, FIXTURE, "main")
    overlap = write_statement(
        tmp_path / "later.csv",
        opening="3,406.16",
        closing="6,300.00",
        rows=[
            ("05 Aug 2026", "UPI/DR/10004/TEST CAFE/YESB/000000004/UPI", "REF000000000000000004",
             "2,000.00", "", "1,406.16"),
            ("10 Aug 2026", "MISC SYNTHETIC ENTRY", "REF000000000000000005",
             "", "5,000.00", "6,406.16"),
            ("12 Aug 2026", "UPI/DR/10006/TEST BOOKS/SBIN/000000006/UPI", "REF000000000000000006",
             "106.16", "", "6,300.00"),
        ],
    )  # fmt: skip
    result = import_statement(engine, settings, overlap, "main")
    assert (result.inserted, result.duplicates) == (1, 2)
    assert _count(engine, RawTransaction) == 6


def test_same_file_can_go_into_a_different_account(env: tuple[Settings, Engine]) -> None:
    settings, engine = env
    import_statement(engine, settings, FIXTURE, "main")
    result = import_statement(engine, settings, FIXTURE, "other")
    assert result.inserted == 5
    assert _count(engine, RawTransaction) == 10


def test_failed_verification_writes_nothing(env: tuple[Settings, Engine], tmp_path: Path) -> None:
    settings, engine = env
    bad = tmp_path / "bad.csv"
    bad.write_text(FIXTURE.read_text().replace('"3,406.16"', '"3,406.17"'))
    with pytest.raises(ImportRefused) as err:
        import_statement(engine, settings, bad, "main")
    assert any("line 15" in p for p in err.value.problems)
    assert (_count(engine, RawTransaction), _count(engine, ImportBatch)) == (0, 0)
    assert not list(settings.raw_dir.glob("*"))  # no orphan original either


def test_unreadable_file_writes_nothing(env: tuple[Settings, Engine], tmp_path: Path) -> None:
    settings, engine = env
    junk = tmp_path / "junk.csv"
    junk.write_text("not,a,statement\n")
    with pytest.raises(ParseError):
        import_statement(engine, settings, junk, "main")
    assert _count(engine, ImportBatch) == 0


def test_unknown_account_is_refused(env: tuple[Settings, Engine]) -> None:
    settings, engine = env
    with pytest.raises(ImportRefused, match="unknown account"):
        import_statement(engine, settings, FIXTURE, "nope")


def test_dry_run_reports_but_writes_nothing(env: tuple[Settings, Engine]) -> None:
    settings, engine = env
    result = import_statement(engine, settings, FIXTURE, "main", dry_run=True)
    assert (result.status, result.inserted, result.duplicates) == ("dry_run", 5, 0)
    assert (_count(engine, RawTransaction), _count(engine, ImportBatch)) == (0, 0)
    assert not list(settings.raw_dir.glob("*"))


def test_dry_run_sees_existing_rows(env: tuple[Settings, Engine], tmp_path: Path) -> None:
    settings, engine = env
    import_statement(engine, settings, FIXTURE, "main")
    other_file = tmp_path / "copy.csv"
    other_file.write_text(FIXTURE.read_text() + "\n")  # different bytes, same transactions
    result = import_statement(engine, settings, other_file, "main", dry_run=True)
    assert (result.inserted, result.duplicates) == (0, 5)
