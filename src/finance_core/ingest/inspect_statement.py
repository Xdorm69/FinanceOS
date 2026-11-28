"""Privacy-safe summary of a statement file.

    uv run python -m finance_core.ingest.inspect_statement data/statement.csv

Purpose: let the owner check that the parser understands the REAL file, and share
the result, without exposing any personal data. The output contains counts,
dates, rupee totals and line numbers only. It never prints a narration,
reference number, name or account detail.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

from finance_core.domain.money import format_paise
from finance_core.ingest.checks import verify_statement
from finance_core.ingest.parsers import detect_parser
from finance_core.ingest.parsers.base import ParseError

# Only these well-known channel words are ever shown. Anything else is bucketed
# as "<other>", because an unknown first word could be a person's name.
_KNOWN_PREFIXES = frozenset(
    {
        "UPI", "NEFT", "IMPS", "RTGS", "ATM", "ATW", "POS", "ECOM", "ACH", "NACH",
        "INT", "CHG", "MB", "IB", "BIL", "CASH", "CHQ", "REV",
    }
)  # fmt: skip


def narration_shape(narration: str) -> str:
    """Reduce a narration to a safe 'shape' such as 'UPI/CR' or '<other>'."""
    tokens = re.split(r"[/\- ]+", narration.strip().upper())
    head = tokens[0] if tokens else ""
    if head not in _KNOWN_PREFIXES:
        return "<other>"
    if len(tokens) > 1 and tokens[1] in {"CR", "DR"}:
        return f"{head}/{tokens[1]}"
    return head


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: python -m finance_core.ingest.inspect_statement <statement.csv>")
        return 2
    path = Path(argv[0])
    try:
        parser = detect_parser(path)
        statement = parser.parse(path)
    except (ParseError, OSError) as exc:
        print(f"FAILED: {exc}")
        return 1

    rows = statement.rows
    meta = statement.meta
    issues = verify_statement(statement)

    print(f"parser: {statement.parser_name} v{statement.parser_version}")
    print(f"transactions: {len(rows)}")
    if rows:
        print(f"dates: {min(r.txn_date for r in rows)} to {max(r.txn_date for r in rows)}")
    if meta.period_start and meta.period_end:
        print(f"statement period: {meta.period_start} to {meta.period_end}")
    if meta.opening_balance_paise is not None:
        print(f"opening balance: {format_paise(meta.opening_balance_paise)}")
    if meta.closing_balance_paise is not None:
        print(f"closing balance: {format_paise(meta.closing_balance_paise)}")
    print(f"total debits:  {format_paise(sum(r.debit_paise for r in rows))}")
    print(f"total credits: {format_paise(sum(r.credit_paise for r in rows))}")

    print("narration shapes:")
    shapes = Counter(narration_shape(r.narration) for r in rows)
    for shape, count in shapes.most_common():
        print(f"  {shape}: {count}")

    same_day = Counter((r.txn_date, r.debit_paise, r.credit_paise) for r in rows)
    twins = sum(1 for n in same_day.values() if n > 1)
    print(f"same-day same-amount groups (dedup stress cases): {twins}")

    if statement.ignored_lines:
        shown = ", ".join(str(n) for n in statement.ignored_lines[:20])
        print(f"non-transaction lines after header: {len(statement.ignored_lines)} (lines {shown})")

    if issues:
        print(f"RECONCILIATION FAILED ({len(issues)} issues):")
        for issue in issues[:20]:
            print(f"  {issue}")
        return 1
    print("reconciliation: OK (every row's balance follows from the one before)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
