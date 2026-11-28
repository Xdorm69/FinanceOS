# Roadmap

Source of truth for milestone status. Design rationale lives in `ARCHITECTURE.md`; this file only tracks progress.

| M | Goal | Status |
|---|---|---|
| M0a | Repo skeleton, tooling, CI, personal-data guard, money + redaction foundations | Done (pending push) |
| M0b | First `BankParser` (AU-format CSV) with balance-chain verification | Built on a 2-row real sample; **awaiting verification on the full real file** (`inspect_statement`) |
| M1 | Immutable ingest + dedup + import batches | Built and tested on synthetic data; **awaiting a real import on your machine** |
| M2 | Normalize + transaction typing | Not started |
| M3 | Categorization rules + decisions + CLI review | Not started |
| M4 | Analytics reports | Not started |
| M5 | Income sources, budgets, allowance plan, events | Not started |
| M6 | FastAPI + n8n + Telegram | Not started |
| M7 | Recurring detection, unusual-spend insights | Not started |
| M8+ | Dashboard, multi-account, moving-out planner, savings goals | Not started |

## M0a notes
- Dependencies are added per milestone. M0a needs only `pydantic`; M1 adds SQLAlchemy, Alembic and Typer; Pandas arrives in M4, FastAPI in M6.
- Pre-commit and CI both run the personal-data guard. CSVs are allowed only under `tests/fixtures/`.

## M1 notes
- Done: accounts, import batches, raw transactions; insert-only triggers; content-addressed raw file store; dedup across overlapping statements; atomic import; `--dry-run`; `finance account add/list`, `finance import`. See ADR 0004.
- Deferred on purpose: the `audit_log` table (import batches already give import traceability; it will arrive with the first user-editable data in M3) and `finance rebuild` (nothing derived exists until M2).
- Known limitation: rows are assumed oldest-first (see ADR 0003).
