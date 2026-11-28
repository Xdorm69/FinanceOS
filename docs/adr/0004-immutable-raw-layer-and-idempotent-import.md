# ADR 0004: Immutable raw layer and idempotent import

Status: accepted (2026-11-28)

## Context
Every report is built on imported statements. If imports can duplicate rows, lose rows halfway, or if stored data can be edited after the fact, no total can be trusted. Statements also overlap in practice (Aug-Oct, then Oct-Dec).

## Decision
- **Original files are kept** byte-for-byte in `data/raw/<sha256>.csv`, read-only, never overwritten. The hash is the identity.
- **Raw tables are insert-only**, enforced by database triggers (`UPDATE`/`DELETE` abort), not just by application discipline. Corrections will be new records in later layers.
- **Import is atomic.** The batch record and all its new rows commit in one transaction; any failure leaves nothing behind. The original file is stored first because it is content-addressed, so an orphan copy is harmless while a batch without its original would break traceability.
- **Nothing is imported unless verification passes** (ADR 0003).
- **Idempotent by two layers:** `(account, file hash)` is unique, so the same file cannot be imported twice; `(account, dedup_key)` is unique, so overlapping files add only new rows.
- **Row identity** (`ingest/dedup.py`) is the account plus every field the bank reported, including the running balance, plus an occurrence number for rows identical in every field.
- **`--dry-run`** runs the full pipeline (parse, verify, dedup against the database) and writes nothing, including no stored file.
- **Migrations are Alembic**, run programmatically on startup; a test fails if the models and the migration drift apart.

## Consequences
- Re-running or overlapping imports is always safe.
- The triggers are SQLite syntax; moving to PostgreSQL requires an equivalent trigger function in a new migration.
- Because a row's identity includes the balance, a bank that later reissues a statement with corrected narration text would be seen as a new row. Narration whitespace is normalised, but a real text change is not; if that happens we will add an explicit reconciliation step rather than loosen the key silently.
- The file is re-hashed after parsing to detect it changing mid-import. Between that check and the commit there is no further lock; acceptable for a single-user tool.
