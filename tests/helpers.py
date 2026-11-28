"""Test helper: write small synthetic statements in the supported CSV format."""

from __future__ import annotations

import csv
from pathlib import Path

# (date, narration, reference, debit, credit, balance) as the bank would print them.
Row = tuple[str, str, str, str, str, str]


def write_statement(path: Path, opening: str, closing: str, rows: list[Row]) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        w = csv.writer(handle)
        w.writerow(["ACCOUNT STATEMENT", "", "", "", "", "", ""])
        w.writerow(
            [
                "Statement Period",
                "01 Aug 2026 to 31 Oct 2026",
                "",
                "",
                "Opening Balance(INR)",
                opening,
                "",
            ]
        )
        w.writerow(["", "", "", "", "Closing Balance(INR)", closing, ""])
        w.writerow(
            [
                "Transaction  Date",
                "Value Date",
                "Description/Narration",
                " Cheque/ Reference No.",
                "Debit (INR)",
                "Credit (INR)",
                "Balance (INR)",
            ]
        )
        for date_text, narration, reference, debit, credit, balance in rows:
            w.writerow(
                [date_text, date_text, narration, reference, debit or "-", credit or "-", balance]
            )
    return path
