from pathlib import Path

import pytest
from typer.testing import CliRunner

from finance_cli.main import app

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_au_statement.csv"
runner = CliRunner()


@pytest.fixture(autouse=True)
def imported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path / "data"))
    runner.invoke(app, ["account", "add", "main", "--bank", "AU"])
    runner.invoke(app, ["import", str(FIXTURE), "--account", "main"])


def _prefix_for(name: str) -> str:
    out = runner.invoke(app, ["counterparty", "list"]).output
    line = next(line for line in out.splitlines() if name in line)
    return line.split()[0]


def test_rebuild_summary_has_counts_and_no_personal_text() -> None:
    result = runner.invoke(app, ["rebuild"])
    assert result.exit_code == 0
    assert "Rebuilt 5 transactions." in result.output
    assert "expense: 2" in result.output and "unknown: 3" in result.output
    assert "3 need your review." in result.output
    for secret in ("TEST PAYER", "TEST SHOP", "TEST CAFE", "REF0000"):
        assert secret not in result.output


def test_counterparty_list_shows_names_for_labelling() -> None:
    runner.invoke(app, ["rebuild"])
    out = runner.invoke(app, ["counterparty", "list"]).output
    assert "TEST SHOP" in out and "TEST CAFE" in out


def test_mark_self_then_rebuild_changes_the_type() -> None:
    runner.invoke(app, ["rebuild"])
    prefix = _prefix_for("TEST SHOP")

    marked = runner.invoke(app, ["counterparty", "mark-self", prefix])
    assert marked.exit_code == 0 and "finance rebuild" in marked.output
    assert "[YOU]" in runner.invoke(app, ["counterparty", "list"]).output

    assert "own_transfer: 1" in runner.invoke(app, ["rebuild"]).output

    runner.invoke(app, ["counterparty", "unmark-self", prefix])
    assert "own_transfer" not in runner.invoke(app, ["rebuild"]).output


def test_bad_prefixes_are_rejected() -> None:
    runner.invoke(app, ["rebuild"])
    short = runner.invoke(app, ["counterparty", "mark-self", "ab"])
    assert short.exit_code == 1 and "at least 4" in short.output
    missing = runner.invoke(app, ["counterparty", "mark-self", "zzzzzz"])
    assert missing.exit_code == 1 and "matches 0" in missing.output
