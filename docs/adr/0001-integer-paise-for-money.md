# ADR 0001: Store and compute all money as integer paise

Status: accepted (2026-11-28)

## Context
Floats cannot represent most decimal fractions exactly, so summing many small payments drifts (`0.1 + 0.2 != 0.3`). A finance tool whose totals do not reconcile with the bank statement is not trustworthy.

## Decision
- Every amount is an `int` number of paise (1 rupee = 100 paise), in memory and in the database.
- Statement text is parsed with `decimal.Decimal` (never `float`) and rejected if it has more than two decimal places.
- Formatting to rupees (with Indian digit grouping) happens only at the display edge.
- `amount_paise` is stored positive; direction (debit/credit) is a separate field.

## Consequences
- Totals are exact and reconcile to the statement to the paisa.
- Every display path must call `format_paise`; raw paise must never be shown to the user.
- Percentages and averages in analytics are computed from integers and rounded only for display.
