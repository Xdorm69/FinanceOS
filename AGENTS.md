# AGENTS.md: Finance OS

Instructions for any AI coding agent (Claude Code, Codex, Cursor, Copilot, etc.) working in this repo.

Personal finance and UPI expense tracker for a single user in India. Read `docs/ARCHITECTURE.md` before making design decisions. If this file and the architecture doc disagree, stop and ask the owner. `CLAUDE.md` carries the same rules for Claude Code; keep the two in sync.

## Project in one paragraph

Import bank-statement CSVs, classify each transaction (expense, income, refund, own-transfer, cash withdrawal, reversal), categorize it with explainable rules, and produce analytics, budgets, and alerts. Automation runs through n8n and Telegram. A Python core library does all the work. FastAPI, a CLI, and n8n are thin shells.

## Working agreement

- The owner is a 3rd-year CS student who wants to **understand** the code. Explain design decisions and non-obvious logic. Do not dump large blocks of unexplained code.
- Work one milestone at a time (roadmap in the architecture doc). Do not build future features early.
- Inspect the real data and existing repo before making data-processing decisions. **Never assume the bank CSV format.**
- Verify before claiming done: run tests, lint, and type checks, and report what you actually ran.
- Update `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, and add an ADR in `docs/adr/` for each significant decision, in the same change as the code.
- Ask before adding dependencies, services, or ML.

## Hard rules (never violate)

1. Never request, accept, or store a UPI PIN, OTP, banking password, or any credential. Never scrape or access banking systems. User-downloaded statements are the only bank data source.
2. Never commit personal data: statements, `*.csv`, `*.db`, `*.sqlite*`, exports, `.env`, secrets, n8n credentials. These live in gitignored `data/` or outside the repo.
3. Tests, fixtures, docs, and examples use **synthetic data only**. Never copy real statement content into the repo.
4. Never expose account numbers, UPI IDs, phone numbers, personal names, or reference IDs in logs, reports, errors, messages, or commits. Use internal ids and aliases, and log through `privacy/redaction`.
5. Raw statement files and raw tables are immutable.
6. Never silently delete or change financial records. Corrections are new records that supersede old ones. Imports are traceable and idempotent.
7. Every automated classification must be reviewable and reversible.

## Architecture rules

- `finance_core` is framework-free typed Python. API, CLI, and n8n contain no business logic.
- Money is **integer paise**. No floats.
- Layers: raw (immutable) → derived (rebuildable) → user decisions (append-only). A rebuild must never lose a user correction. System decisions are recomputed, not stored (ADR 0005).
- Precedence: user decision on transaction > user rule > system rule > fallback (`unknown` / `Uncategorized`, `needs_review=true`).
- Classify transaction **type** before **category**. Never treat every debit as an expense or every credit as income.
- Low confidence means flag for review, not a guess.
- Bank-specific parsing lives only in `ingest/parsers/` behind `BankParser`.
- Rules are data (TOML files in `classify/rules/`, plus user rules in the DB from M3), not hard-coded branches.
- Keep SQL portable (SQLite now, PostgreSQL later). Schema changes only via Alembic migrations.
- n8n is orchestration only; exported workflows in `workflows/` contain no secrets.

## Setup and commands

Keep accurate. Run everything through `uv run`.

```
install:  uv sync
hooks:    uv run pre-commit install        # once per clone
test:     uv run pytest
lint:     uv run ruff check . && uv run ruff format --check .
types:    uv run mypy
guard:    python scripts/check_no_personal_data.py $(git ls-files)

account:  uv run finance account add <label> --bank <bank>
          uv run finance account list
import:   uv run finance import <file> --account <label> [--dry-run]
inspect:  uv run python -m finance_core.ingest.inspect_statement <file>   # privacy-safe summary
rebuild:  uv run finance rebuild            # re-derive transactions from raw; safe any time
payees:   uv run finance counterparty list  # shows names: private, do not paste
          uv run finance counterparty mark-self <key-prefix>   # then: finance rebuild
```

Never print or log payee names, narrations or reference numbers from agent code; only `counterparty list` may show names, and only to the owner.

Data lives in `data/` (override with `FINANCE_DATA_DIR`): `finance.db` and `raw/<sha256>.csv`.

## Layout

```
docs/              ARCHITECTURE.md, ROADMAP.md, adr/
src/finance_core/  domain/ ingest/ classify/ analytics/ storage/ privacy/
src/finance_api/   FastAPI routers, auth
src/finance_cli/   Typer commands
(seed rules)         src/finance_core/classify/rules/*.toml
tests/             unit/, golden/, fixtures/ (synthetic only)
workflows/         n8n exports
data/              gitignored
```

## Conventions

- Type hints everywhere; Pydantic at boundaries; small pure functions for classification and analytics.
- Parsers return typed `RawRow` objects and fail loudly on bad rows. Never drop rows silently.
- Tests: unit tests for rules and typing; golden-file tests (fixed synthetic CSV + decisions → fixed output); property tests for dedup and rebuild idempotence; a redaction test with synthetic PII.
- Small, focused commits whose messages explain why. Never commit with failing tests.

## Definition of done

1. Code, tests, lint, and types pass, and you ran them.
2. Verified on synthetic data. Real data is touched only by the owner's local run.
3. Docs and ADRs updated.
4. A short explanation of what was built and why, plus what the owner should review next.

## Ask the owner first when

Bank formats are unclear, a rule for own-transfers is ambiguous, categories change, a change touches privacy, or a dependency would be added.
