from pathlib import Path

import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from finance_core.classify import rebuild as rebuild_module
from finance_core.classify.rebuild import rebuild_transactions
from finance_core.config import Settings
from finance_core.ingest.importer import import_statement
from finance_core.storage.db import open_database
from finance_core.storage.models import Account, Counterparty, RawTransaction, Transaction

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_au_statement.csv"


@pytest.fixture
def env(tmp_path: Path) -> tuple[Settings, Engine]:
    settings = Settings(data_dir=tmp_path / "data")
    engine = open_database(settings)
    with Session(engine) as session:
        session.add(Account(label="main", bank="AU"))
        session.commit()
    import_statement(engine, settings, FIXTURE, "main")
    return settings, engine


def _snapshot(engine: Engine) -> list[tuple[int, str, int, str, str]]:
    with Session(engine) as session:
        return [
            (t.raw_id, t.txn_type, t.amount_paise, t.direction, t.type_rule_id)
            for t in session.scalars(select(Transaction).order_by(Transaction.raw_id))
        ]


def _mark_self(engine: Engine, display_name: str) -> None:
    with Session(engine) as session:
        cp = session.scalars(
            select(Counterparty).where(Counterparty.display_name == display_name)
        ).one()
        cp.is_self = True
        session.commit()


def test_rebuild_types_every_row_and_flags_uncertain_ones(env: tuple[Settings, Engine]) -> None:
    settings, engine = env
    result = rebuild_transactions(engine, settings)
    assert result.total == 5
    # 2 UPI debits -> expense; 3 credits -> unknown (never silently income)
    assert result.by_type == {"expense": 2, "unknown": 3}
    assert result.needs_review == 3


def test_transactions_carry_clean_fields_and_an_explanation(env: tuple[Settings, Engine]) -> None:
    settings, engine = env
    rebuild_transactions(engine, settings)
    with Session(engine) as session:
        for t in session.scalars(select(Transaction)):
            assert t.amount_paise > 0
            assert t.direction in {"debit", "credit"}
            assert t.type_rule_id and t.type_reason
    # the 4 UPI rows produce 4 payees; the free-text row has none
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Counterparty)) == 4


def test_rebuild_is_idempotent(env: tuple[Settings, Engine]) -> None:
    settings, engine = env
    rebuild_transactions(engine, settings)
    first = _snapshot(engine)
    rebuild_transactions(engine, settings)
    assert _snapshot(engine) == first
    with Session(engine) as session:
        assert session.scalar(select(func.count()).select_from(Counterparty)) == 4


def test_marking_a_payee_as_yourself_survives_rebuilds_and_changes_the_type(
    env: tuple[Settings, Engine],
) -> None:
    settings, engine = env
    rebuild_transactions(engine, settings)
    _mark_self(engine, "TEST SHOP")

    for _ in range(2):  # twice: the label must persist, not be reset by a rebuild
        result = rebuild_transactions(engine, settings)
        assert result.by_type == {"expense": 1, "own_transfer": 1, "unknown": 3}


def test_rebuild_never_touches_the_raw_layer(env: tuple[Settings, Engine]) -> None:
    settings, engine = env

    def raw() -> list[tuple[int, str, str]]:
        with Session(engine) as session:
            return [
                (r.id, r.raw_json, r.dedup_key)
                for r in session.scalars(select(RawTransaction).order_by(RawTransaction.id))
            ]

    before = raw()
    rebuild_transactions(engine, settings)
    rebuild_transactions(engine, settings)
    assert raw() == before


def test_failed_rebuild_leaves_previous_transactions_intact(
    env: tuple[Settings, Engine], monkeypatch: pytest.MonkeyPatch
) -> None:
    settings, engine = env
    rebuild_transactions(engine, settings)
    good = _snapshot(engine)

    real = rebuild_module.normalize
    calls = {"n": 0}

    def flaky(*args, **kwargs):  # type: ignore[no-untyped-def]
        calls["n"] += 1
        if calls["n"] == 3:
            raise RuntimeError("boom")
        return real(*args, **kwargs)

    monkeypatch.setattr(rebuild_module, "normalize", flaky)
    with pytest.raises(RuntimeError):
        rebuild_transactions(engine, settings)
    assert _snapshot(engine) == good  # all-or-nothing


def test_rebuild_with_nothing_imported(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data")
    result = rebuild_transactions(open_database(settings), settings)
    assert (result.total, result.by_type, result.needs_review) == (0, {}, 0)


def test_secret_key_is_created_in_the_data_directory(env: tuple[Settings, Engine]) -> None:
    settings, engine = env
    rebuild_transactions(engine, settings)
    assert (settings.data_dir / "counterparty.key").exists()
