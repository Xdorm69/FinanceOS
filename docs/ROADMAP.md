# Roadmap

Source of truth for milestone status. Design rationale lives in `ARCHITECTURE.md`; this file only tracks progress.

| M | Goal | Status |
|---|---|---|
| M0a | Repo skeleton, tooling, CI, personal-data guard, money + redaction foundations | Done (pending push) |
| M0b | First `BankParser` (AU-format CSV) with balance-chain verification | Built on a 2-row real sample; **awaiting verification on the full real file** (`inspect_statement`) |
| M1 | Immutable ingest + dedup + import batches | Not started |
| M2 | Normalize + transaction typing | Not started |
| M3 | Categorization rules + decisions + CLI review | Not started |
| M4 | Analytics reports | Not started |
| M5 | Income sources, budgets, allowance plan, events | Not started |
| M6 | FastAPI + n8n + Telegram | Not started |
| M7 | Recurring detection, unusual-spend insights | Not started |
| M8+ | Dashboard, multi-account, moving-out planner, savings goals | Not started |

## M0a notes
- Dependencies are added per milestone. M0a needs only `pydantic`; SQLAlchemy/Alembic arrive in M1, Pandas in M4, FastAPI/Typer in M6/M1.
- Pre-commit and CI both run the personal-data guard. CSVs are allowed only under `tests/fixtures/`.
