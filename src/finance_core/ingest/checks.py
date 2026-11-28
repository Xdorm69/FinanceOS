"""Integrity checks that run on every parsed statement before it may be imported.

The key idea is the *balance chain*: each row's balance must equal the previous
balance plus credit minus debit, starting from the statement's opening balance.
If we ever misread a column, drop a row, or the bank changes its format, the
chain breaks at the exact line. That makes parsing verifiable instead of
trusted, and it is why a running-balance column matters so much.
"""

from __future__ import annotations

from finance_core.domain.money import format_paise
from finance_core.ingest.models import ParsedStatement


def verify_statement(statement: ParsedStatement) -> list[str]:
    """Return a list of problems (empty list means the statement is consistent).

    Messages contain line numbers and rupee totals only, never narrations.
    """
    issues: list[str] = []
    meta = statement.meta
    previous = meta.opening_balance_paise

    for row in statement.rows:
        if previous is not None:
            expected = previous + row.credit_paise - row.debit_paise
            if expected != row.balance_paise:
                issues.append(f"line {row.row_number}: balance does not follow from the one before")
        # Judge the next row against what the bank actually reported, so one bad
        # row produces one issue instead of poisoning every row after it.
        previous = row.balance_paise

        if (
            meta.period_start
            and meta.period_end
            and not (meta.period_start <= row.txn_date <= meta.period_end)
        ):
            issues.append(f"line {row.row_number}: date is outside the statement period")

    if statement.rows and meta.closing_balance_paise is not None:
        last = statement.rows[-1].balance_paise
        if last != meta.closing_balance_paise:
            issues.append(
                f"last row balance {format_paise(last)} != "
                f"closing balance {format_paise(meta.closing_balance_paise)}"
            )

    if meta.opening_balance_paise is not None and meta.closing_balance_paise is not None:
        credits = sum(r.credit_paise for r in statement.rows)
        debits = sum(r.debit_paise for r in statement.rows)
        if meta.opening_balance_paise + credits - debits != meta.closing_balance_paise:
            issues.append("opening + credits - debits does not equal closing balance")

    return issues
