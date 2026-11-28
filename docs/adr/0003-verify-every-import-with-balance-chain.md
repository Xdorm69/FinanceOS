# ADR 0003: Verify every parsed statement with a balance chain

Status: accepted (2026-11-28)

## Context
The statement has a running balance column and opening/closing balances. A parser that silently misreads one column or drops one row would corrupt every report built on it, and we would not notice.

## Decision
- After parsing, `verify_statement` checks that each row's balance equals the previous balance plus credit minus debit, starting from the opening balance; that the last balance equals the closing balance; that totals reconcile; and that dates fall inside the statement period.
- A statement with any issue must not be imported (enforced from M1). Issues report line numbers and rupee totals only.
- Non-transaction lines after the header are collected in `ignored_lines` and reported, never silently dropped.
- The parser fails loudly (`ParseError`) on any unreadable transaction row. Error text never includes cell contents.
- The parser extracts only balances and period from the header block. Name, address, account number and nominee are never read.

## Consequences
- Parsing is verifiable rather than trusted, and format changes by the bank surface immediately at an exact line.
- The check assumes rows are in ascending file order. If a future export is newest-first, the chain will fail loudly and we will add explicit ordering support then.
- The running balance also gives duplicate detection (M1) a strong tie-breaker for identical same-day payments.
