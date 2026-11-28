# CLAUDE.md: Finance OS

Personal finance and UPI expense tracker for a single user in India. Read `docs/ARCHITECTURE.md` before making design decisions. If this file and the architecture doc disagree, stop and ask.

## Working agreement

- The owner is a 3rd-year CS (AI/ML) student who wants to **understand** the project as it is built. Explain important design decisions, trade-offs, and non-obvious code. No large blocks of unexplained code.
- Build incrementally, one milestone at a time (see roadmap in the architecture doc). Do not implement future features early.
- Inspect real data and the existing repo before making data-processing decisions. **Never assume the bank CSV format.**
- Verify before claiming done: run tests, linters, and type checks. Report what you actually ran.
- Keep docs current: update `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and add an ADR in `docs/adr/` for every significant technical decision, in the same change as the code.
- Prefer the simplest design that works. Ask before adding dependencies, services, or ML.

## Hard privacy and safety rules (never violate)

1. Never ask for, accept, or store a UPI PIN, OTP, banking password, or any credential. Never scrape banking apps or access banks in any way. Statements the user downloads are the only bank data source.
2. Never commit personal data: statements, `*.csv`, `*.db`, `*.sqlite*`, exports, `.env`, secrets, n8n credentials. They live in `data/` (gitignored) or outside the repo.
3. Tests, fixtures, docs, and examples use **synthetic data only**. If the user pastes a real statement sample, do not copy it into any repo file; work from a redacted version.
4. Never expose account numbers, UPI IDs, phone numbers, personal names, or transaction reference IDs in logs, reports, error messages, Telegram messages, or commits. Use internal ids and aliases. Route all logging through `privacy/redaction`.
5. Raw statement files are immutable: never modify or delete them. Raw tables are insert-only.
6. Never silently delete or change financial records. Corrections are new rows that supersede old ones. Imports are traceable (batch id, file hash) and idempotent.
7. Every automated classification must be reviewable and reversible.

## Architecture rules

- **Core is framework-free.** `finance_core` contains domain logic as plain typed Python. FastAPI, the CLI, and n8n call into it and contain no business logic.
- **Money is integer paise.** Never use floats for money. Format only at the display edge.
- **Layers:** raw (immutable) → derived (rebuildable) → user decisions (append-only). Derived tables must be fully rebuildable from raw plus user decisions and user-owned labels, and a rebuild must never lose a user correction. System decisions are recomputed, not stored (ADR 0005).
- **Precedence:** user decision on transaction > user rule > system rule > fallback (`unknown` / `Uncategorized`, `needs_review=true`). Do not change this order without an ADR.
- **Typing before categorizing:** classify each transaction as expense, income, refund, own_transfer, cash_withdrawal, reversal, or unknown **before** assigning a category. Never treat every debit as an expense or every credit as income.
- **Uncertain is a valid answer.** Flag low-confidence results for review rather than guessing.
- **Bank-specific code lives only in `ingest/parsers/`** behind the `BankParser` interface.
- **n8n is orchestration only.** Exported workflows go in `workflows/` with no secrets.
- Keep SQL portable (SQLite now, PostgreSQL later). Schema changes go through Alembic migrations, never ad hoc.
- Every decision stores its source, rule id, confidence, and a human-readable reason.

## Stack

Python 3.12+, Pandas, Pydantic, SQLAlchemy 2.0, Alembic, FastAPI, Typer, pytest, ruff, mypy. SQLite first. n8n and Telegram Bot API for automation. Next.js + TypeScript dashboard later.

## Repo layout

```
docs/            ARCHITECTURE.md, ROADMAP.md, adr/
src/finance_core/  domain/ ingest/ classify/ analytics/ storage/ privacy/
src/finance_api/   FastAPI routers and auth
src/finance_cli/   Typer commands
(seed rules)       src/finance_core/classify/rules/*.toml
tests/           unit/, golden/, fixtures/ (synthetic only)
workflows/       n8n exports
data/            gitignored: raw statements, DB, exports
```

## Commands

Keep these accurate. Run everything through `uv run`.

```
install:   uv sync
hooks:     uv run pre-commit install        # once per clone
test:      uv run pytest
lint:      uv run ruff check . && uv run ruff format --check .
types:     uv run mypy
guard:     python scripts/check_no_personal_data.py $(git ls-files)

account:   uv run finance account add <label> --bank <bank>
           uv run finance account list
import:    uv run finance import <file> --account <label> [--dry-run]
inspect:   uv run python -m finance_core.ingest.inspect_statement <file>   # privacy-safe summary
rebuild:   uv run finance rebuild            # re-derive transactions from raw; safe any time
payees:    uv run finance counterparty list  # shows names: private, do not paste
           uv run finance counterparty mark-self <key-prefix>   # then: finance rebuild
```

Never print or log payee names, narrations or reference numbers from agent code; only `counterparty list` may show names, and only to the owner.

Data lives in `data/` (override with `FINANCE_DATA_DIR`): `finance.db` and `raw/<sha256>.csv`.

## Code conventions

- Type hints everywhere; pydantic models for boundaries; small pure functions for classification and analytics.
- Parsers return typed `RawRow` objects and fail loudly on unparseable rows. Never drop rows silently.
- Rules live as data (TOML files in `classify/rules/`, plus user rules in the DB from M3), not hard-coded `if` chains.
- Tests: unit tests for rules and typing; **golden-file tests** (fixed synthetic CSV + fixed decisions → fixed output); property tests for dedup and for rebuild idempotence; a redaction test using synthetic PII patterns.
- Commits are small and focused, with messages that explain why. Never commit with failing tests.

## Definition of done (per milestone)

1. Code, tests, and type checks pass, and you ran them.
2. Behavior verified on synthetic data, and on the user's real data only through the user's local run, never copied into the repo.
3. Docs and ADRs updated.
4. A short explanation of what was built and why, plus what the user should try or review next.

## When unsure

Ask the user rather than guessing about: bank formats, what counts as an own-transfer, category taxonomy changes, anything touching privacy rules, or adding dependencies.
