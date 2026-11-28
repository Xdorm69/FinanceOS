import importlib.util
from pathlib import Path

import pytest

# scripts/ is not a package, so load the hook by path.
_spec = importlib.util.spec_from_file_location(
    "check_no_personal_data",
    Path(__file__).resolve().parents[2] / "scripts" / "check_no_personal_data.py",
)
assert _spec and _spec.loader
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)


@pytest.mark.parametrize(
    "path",
    [
        "statement.csv",
        "data/raw/abc.csv",
        "finance.db",
        "local.sqlite3",
        ".env",
        ".env.production",
        "export.xlsx",
        "tests/unit/leaked.csv",
    ],
)
def test_blocks_personal_data(path: str) -> None:
    assert guard.violation(path) is not None


@pytest.mark.parametrize(
    "path",
    [
        "src/finance_core/domain/money.py",
        "tests/fixtures/synthetic_bank.csv",
        ".env.example",
        "docs/ARCHITECTURE.md",
    ],
)
def test_allows_safe_files(path: str) -> None:
    assert guard.violation(path) is None
