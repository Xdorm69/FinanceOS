from pathlib import Path

import pytest
from typer.testing import CliRunner

from finance_cli.main import app

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_au_statement.csv"
runner = CliRunner()


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINANCE_DATA_DIR", str(tmp_path / "data"))


def test_account_add_and_list() -> None:
    assert runner.invoke(app, ["account", "add", "main", "--bank", "AU"]).exit_code == 0
    out = runner.invoke(app, ["account", "list"]).output
    assert "main" in out and "AU" in out


def test_duplicate_account_label_is_rejected() -> None:
    runner.invoke(app, ["account", "add", "main", "--bank", "AU"])
    result = runner.invoke(app, ["account", "add", "main", "--bank", "AU"])
    assert result.exit_code == 1
    assert "already exists" in result.output


def test_import_flow_and_idempotence_without_leaking_contents() -> None:
    runner.invoke(app, ["account", "add", "main", "--bank", "AU"])

    dry = runner.invoke(app, ["import", str(FIXTURE), "--account", "main", "--dry-run"])
    assert dry.exit_code == 0 and "would add 5 new rows" in dry.output

    first = runner.invoke(app, ["import", str(FIXTURE), "--account", "main"])
    assert first.exit_code == 0 and "Imported 5 new rows" in first.output

    again = runner.invoke(app, ["import", str(FIXTURE), "--account", "main"])
    assert again.exit_code == 0 and "already imported" in again.output

    for secret in ("TEST PAYER", "TEST SHOP", "REF0000", "Test User"):
        assert secret not in first.output + again.output + dry.output


def test_import_into_missing_account_fails_cleanly() -> None:
    result = runner.invoke(app, ["import", str(FIXTURE), "--account", "ghost"])
    assert result.exit_code == 1
    assert "Nothing was written" in result.output


def test_bad_statement_is_refused(tmp_path: Path) -> None:
    runner.invoke(app, ["account", "add", "main", "--bank", "AU"])
    bad = tmp_path / "bad.csv"
    bad.write_text(FIXTURE.read_text().replace('"3,406.16"', '"3,406.17"'))
    result = runner.invoke(app, ["import", str(bad), "--account", "main"])
    assert result.exit_code == 1
    assert "refused" in result.output and "line 15" in result.output
