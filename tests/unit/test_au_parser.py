"""Parser tests run on a fully synthetic fixture (no real data)."""

from datetime import date
from pathlib import Path

import pytest

from finance_core.ingest.checks import verify_statement
from finance_core.ingest.inspect_statement import main, narration_shape
from finance_core.ingest.parsers import detect_parser
from finance_core.ingest.parsers.au_sfb import AuSfbCsvParser
from finance_core.ingest.parsers.base import ParseError

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "synthetic_au_statement.csv"


def test_detects_format() -> None:
    assert isinstance(detect_parser(FIXTURE), AuSfbCsvParser)


def test_does_not_detect_other_files(tmp_path: Path) -> None:
    other = tmp_path / "other.csv"
    other.write_text("a,b,c\n1,2,3\n")
    with pytest.raises(ParseError):
        detect_parser(other)


def test_parses_meta_without_personal_fields() -> None:
    meta = AuSfbCsvParser().parse(FIXTURE).meta
    assert meta.opening_balance_paise == 269666
    assert meta.closing_balance_paise == 640616
    assert (meta.period_start, meta.period_end) == (date(2026, 8, 1), date(2026, 10, 31))
    # The model has no name/address/account fields at all.
    assert set(type(meta).model_fields) == {
        "period_start",
        "period_end",
        "opening_balance_paise",
        "closing_balance_paise",
    }


def test_parses_rows_exactly() -> None:
    rows = AuSfbCsvParser().parse(FIXTURE).rows
    assert len(rows) == 5
    first = rows[0]
    assert (first.txn_date, first.credit_paise, first.debit_paise) == (date(2026, 8, 1), 57000, 0)
    assert first.balance_paise == 326666
    assert rows[3].debit_paise == 200000  # quoted amount with a thousands comma
    assert rows[4].credit_paise == 500000


def test_multiline_address_does_not_break_line_numbers() -> None:
    # Header is on physical line 12 (the address spans two lines); first row is 13.
    assert AuSfbCsvParser().parse(FIXTURE).rows[0].row_number == 13


def test_fixture_reconciles() -> None:
    assert verify_statement(AuSfbCsvParser().parse(FIXTURE)) == []


def test_tampered_balance_is_caught_at_the_right_line(tmp_path: Path) -> None:
    bad = tmp_path / "tampered.csv"
    bad.write_text(FIXTURE.read_text().replace('"3,406.16"', '"3,406.17"'))
    issues = verify_statement(AuSfbCsvParser().parse(bad))
    assert any(i.startswith("line 15:") for i in issues)


def test_dropped_row_is_caught(tmp_path: Path) -> None:
    lines = FIXTURE.read_text().splitlines(keepends=True)
    gone = tmp_path / "dropped.csv"
    gone.write_text("".join(line for line in lines if "TEST SHOP" not in line))
    assert verify_statement(AuSfbCsvParser().parse(gone)) != []


def test_bad_amount_fails_loudly_without_leaking_content(tmp_path: Path) -> None:
    bad = tmp_path / "bad_amount.csv"
    bad.write_text(FIXTURE.read_text().replace("570.00", "5x0.00"))
    with pytest.raises(ParseError) as err:
        AuSfbCsvParser().parse(bad)
    assert "line 13" in str(err.value)
    assert "5x0" not in str(err.value)


def test_non_transaction_footer_is_reported_not_hidden(tmp_path: Path) -> None:
    f = tmp_path / "footer.csv"
    f.write_text(FIXTURE.read_text() + "This is a computer generated statement,,,,,,\n")
    statement = AuSfbCsvParser().parse(f)
    assert len(statement.rows) == 5
    assert statement.ignored_lines == [18]


def test_row_repr_hides_narration_and_reference() -> None:
    row = AuSfbCsvParser().parse(FIXTURE).rows[0]
    text = repr(row)
    assert "TEST PAYER" not in text
    assert "REF0000" not in text


def test_inspect_output_contains_no_personal_text(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(FIXTURE)]) == 0
    out = capsys.readouterr().out
    for secret in ("TEST PAYER", "TEST SHOP", "TEST CAFE", "REF0000", "000000001", "Test User"):
        assert secret not in out
    assert "reconciliation: OK" in out
    assert "UPI/CR: 2" in out
    assert "UPI/DR: 2" in out
    assert "<other>: 1" in out


@pytest.mark.parametrize(
    ("narration", "shape"),
    [
        ("UPI/CR/1/SOMEONE/ICIC/2/UPI", "UPI/CR"),
        ("UPI/DR/1/SOMEONE/ICIC/2/UPI", "UPI/DR"),
        ("NEFT-ABC123", "NEFT"),
        ("RAHUL SHARMA", "<other>"),  # a name must never surface as a "shape"
        ("", "<other>"),
    ],
)
def test_narration_shape_is_safe(narration: str, shape: str) -> None:
    assert narration_shape(narration) == shape
