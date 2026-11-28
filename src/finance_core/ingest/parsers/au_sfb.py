"""Parser for the account-statement CSV with a metadata block above the table.

Format facts, all taken from a real (redacted) sample:
  * ~10 lines of account metadata come first; the address is a quoted field that
    spans two physical lines, so we must use a real CSV reader, not line.split.
  * The table header has irregular spacing ("Transaction  Date",
    " Cheque/ Reference No."), so headers are compared with whitespace removed.
  * Dates look like "01 Aug 2026"; amounts have thousands commas and "-" means
    "nothing in this column"; a running balance column is present.

The parser name is inferred from the IFSC prefix in the sample (AUB...), which
suggests AU Small Finance Bank. That is an inference to be confirmed.
"""

from __future__ import annotations

import csv
import io
from datetime import date
from pathlib import Path

from finance_core.domain.money import MoneyParseError, parse_rupees_to_paise
from finance_core.ingest.models import ParsedStatement, RawRow, StatementMeta
from finance_core.ingest.parsers.base import ParseError

# Explicit month table: strptime("%b") depends on the machine's locale.
_MONTHS = {
    m: i
    for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1
    )
}

_HEADER = (
    "transactiondate",
    "valuedate",
    "description/narration",
    "cheque/referenceno.",
    "debit(inr)",
    "credit(inr)",
    "balance(inr)",
)


def _norm(cell: str) -> str:
    """Lowercase and strip ALL whitespace so spacing quirks cannot break matching."""
    return "".join(cell.split()).lower()


def _parse_date(text: str) -> date:
    parts = text.split()
    if len(parts) != 3 or parts[1].lower() not in _MONTHS:
        raise ValueError("unrecognised date")
    return date(int(parts[2]), _MONTHS[parts[1].lower()], int(parts[0]))


def _is_header(record: list[str]) -> bool:
    return tuple(_norm(c) for c in record[:7]) == _HEADER


def _amount(text: str) -> int:
    """'-' or empty means no amount in this column; otherwise exact paise."""
    stripped = text.strip()
    if stripped in {"", "-"}:
        return 0
    return parse_rupees_to_paise(stripped)


class AuSfbCsvParser:
    name = "au_sfb_csv"
    version = "1"

    def detect(self, path: Path) -> bool:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        return any(_is_header(rec) for rec in csv.reader(io.StringIO(text)))

    def parse(self, path: Path) -> ParsedStatement:
        text = path.read_text(encoding="utf-8-sig")
        reader = csv.reader(io.StringIO(text))

        header_seen = False
        header_vals: dict[str, str] = {}
        rows: list[RawRow] = []
        ignored: list[int] = []

        for record in reader:
            line = reader.line_num
            if not header_seen:
                if _is_header(record):
                    header_seen = True
                else:
                    self._scan_meta(record, header_vals)
                continue
            if not any(c.strip() for c in record):
                continue
            try:
                _parse_date(record[0].strip())
            except ValueError:
                ignored.append(line)  # not a transaction line; report, don't hide
                continue
            rows.append(self._row(line, record))

        if not header_seen:
            raise ParseError("transaction table header not found")
        return ParsedStatement(
            parser_name=self.name,
            parser_version=self.version,
            meta=self._meta(header_vals),
            rows=rows,
            ignored_lines=ignored,
        )

    @staticmethod
    def _scan_meta(record: list[str], found: dict[str, str]) -> None:
        # Labels and values sit side by side ("Opening Balance(INR)", "2,696.66").
        wanted = {
            "openingbalance(inr)": "opening",
            "closingbalance(inr)": "closing",
            "statementperiod": "period",
        }
        for i, cell in enumerate(record[:-1]):
            key = wanted.get(_norm(cell))
            if key:
                found[key] = record[i + 1]

    @staticmethod
    def _meta(found: dict[str, str]) -> StatementMeta:
        try:
            start = end = None
            if "period" in found:
                left, _, right = found["period"].partition(" to ")
                start, end = _parse_date(left.strip()), _parse_date(right.strip())
            return StatementMeta(
                period_start=start,
                period_end=end,
                opening_balance_paise=(
                    parse_rupees_to_paise(found["opening"]) if "opening" in found else None
                ),
                closing_balance_paise=(
                    parse_rupees_to_paise(found["closing"]) if "closing" in found else None
                ),
            )
        except (ValueError, MoneyParseError) as exc:
            raise ParseError("statement header block could not be read") from exc

    @staticmethod
    def _row(line: int, record: list[str]) -> RawRow:
        if len(record) < 7:
            raise ParseError(f"line {line}: expected 7 columns, found {len(record)}")
        try:
            return RawRow(
                row_number=line,
                txn_date=_parse_date(record[0].strip()),
                value_date=_parse_date(record[1].strip()),
                narration=record[2].strip(),
                reference=record[3].strip(),
                debit_paise=_amount(record[4]),
                credit_paise=_amount(record[5]),
                balance_paise=parse_rupees_to_paise(record[6]),
            )
        except (ValueError, MoneyParseError):
            # Pydantic's own error text can echo input values, so it is not
            # chained (`from None`); we say only which line failed.
            raise ParseError(f"line {line}: a transaction row could not be read") from None
