# Finance OS: Architecture Plan (v0.1)

Status: proposal, before any code. Workspace and repo were empty and no bank CSV was available, so everything about the statement format is deliberately isolated behind one adapter (see 4.1) and must be confirmed against a real, redacted sample.

---

## 1. Design principles

1. **Raw data is immutable.** Original statements are stored once, read-only, identified by SHA-256. Everything else is derived and can be rebuilt.
2. **Decisions are append-only and explainable.** Every classification records who/what decided it (user, rule, fallback), why, and when. Nothing is overwritten; "undo" means a newer decision supersedes it.
3. **User beats rules.** Precedence is fixed and testable (see 5).
4. **Uncertain is a first-class result.** Low confidence means `needs_review`, never a guess.
5. **Money is integer paise.** No floats anywhere in storage or arithmetic.
6. **Core logic is framework-free.** Parsing, classification, and analytics are plain Python functions over typed objects. FastAPI, CLI, and n8n are thin shells on top.
7. **Simplest thing that works.** Modular monolith, one SQLite file, one process. No microservices, no queues, no ML until rules plateau.

---

## 2. System overview

```
 Bank CSV ──► [ Ingest ] ──► raw_transactions (immutable)
                                  │
                           [ Normalize ]
                                  │
                           [ Classify type ]  expense | income | refund | own-transfer |
                                  │           cash-withdrawal | reversal | unknown
                           [ Categorize ]
                                  │
                         transactions (derived) ◄── user overrides / rules
                                  │
              ┌───────────────────┼────────────────────┐
         [ Analytics ]       [ Budgets ]          [ Events/outbox ]
              │                   │                    │
              └──────────► FastAPI (localhost, token auth) ◄──── n8n ◄──► Telegram
                                  │
                      CLI (day 1)   Next.js dashboard (later)
```

**Components**

| Component | Responsibility | Tech |
|---|---|---|
| `finance_core` | Domain model, parsers, classifier, analytics, budgets | Python, Pandas, Pydantic |
| Storage | Transactions, rules, decisions, audit | SQLite + SQLAlchemy 2.0 + Alembic |
| API | Expose core over HTTP for n8n and dashboard | FastAPI |
| CLI | Import, review, rebuild, report (first interface) | Typer |
| n8n | Scheduling and message routing only. **No business logic.** | n8n |
| Telegram | Notifications and manual cash entry | Via n8n nodes |
| Dashboard | Later | Next.js + TypeScript |

**Why a core library plus thin shells:** n8n workflows are hard to test and version. Keeping all rules in Python means they are unit-tested, and n8n becomes a replaceable scheduler. If you drop n8n later, nothing breaks.

**Why SQLite now:** single user, single writer, zero ops. SQLAlchemy plus Alembic keeps the PostgreSQL move a config change, as long as we avoid SQLite-only SQL.

---

## 3. Data model

All tables carry `created_at`. Derived tables can be truncated and rebuilt from raw plus user decisions.

**Source layer (immutable)**
- `accounts`: id, label, bank, type (savings/wallet/cash), currency.
- `import_batches`: id, account_id, file_sha256, original_filename, parser_name, parser_version, row_count, inserted_count, duplicate_count, status, imported_at. Unique on `(account_id, file_sha256)` so the same file cannot be imported twice.
- `raw_transactions`: id, batch_id, row_number, `raw_json` (the row exactly as parsed), `dedup_key`. Never updated or deleted.

**Derived layer (rebuildable)**
- `transactions`: id, raw_id (nullable for manual entries), account_id, posted_at, amount_paise (always positive), direction (debit/credit), balance_after_paise (nullable), description_clean, channel (upi/atm/neft/imps/card/other), counterparty_key, merchant_id, `txn_type`, `category_id`, `needs_review`, `source` (statement/manual).
- `merchants`: id, display_name, default_category_id. `merchant_aliases`: pattern → merchant.
- `counterparties`: `counterparty_key` is an HMAC of the UPI ID/name using a local secret, so the same payee groups together without raw identifiers appearing in logs or reports. User gives it a friendly alias ("Mess", "Roommate").

**Decision layer (append-only)**
- `decisions`: id, **raw_id**, field (`txn_type` | `category`), value, `source` (user | user_rule), created_at, superseded_by. *(M3. Revised in ADR 0005: only USER decisions are stored. System decisions are recomputed on every rebuild and recorded on the derived row as rule id, confidence and reason. Decisions point at `raw_id`, which never changes, so they survive any rebuild.)*
- Rules are data: system rules ship as TOML in `src/finance_core/classify/rules/` (stdlib `tomllib`, no extra dependency); user rules are added in M3. *(Originally planned as YAML; see ADR 0005.)*

**Built in M2 (supersedes the `counterparties` sketch above):** `counterparties(key, display_name, is_self)` is user-owned data, not derived. `is_self` marks your own accounts. `transactions` carries `type_rule_id`, `type_confidence`, `type_reason`, `needs_review`.

**Finance layer**
- `income_sources`: id, name, kind (allowance | salary | internship | freelance | other), expected_amount, expected_day, counterparty_key. Credits matching a source are "regular income"; other credits are "occasional" or refunds.
- `budgets`: category_id, month, limit_paise, alert_thresholds (e.g. 80/100).
- `plans`: month, allowance_expected, planned_spend, planned_save, buffer. This is the allowance split you asked for.
- `recurring_items`: name, expected_amount, cadence, next_due, category. Later: auto-detected suggestions.
- `events` (outbox): id, type (`statement_processed`, `budget_threshold`, `unusual_expense`, `bill_due`), payload, delivered_at. n8n reads pending events, so alerts are never lost if n8n is down.
- `audit_log`: who/what/when for imports, rebuilds, and manual edits.

---

## 4. Pipeline in detail

### 4.1 Ingest (the only bank-specific code)
- `BankParser` interface: `detect(file) -> bool`, `parse(file) -> list[RawRow]`. One adapter per bank/format. A second bank or account adds a file, not a redesign.
- Steps: hash the file, copy it into `data/raw/<sha256>.csv` (read-only), parse, write `raw_transactions`, create the `import_batch`.
- **Dedup:** `dedup_key = hash(account, date, amount, direction, normalized_description, balance_after)`. Two legitimately identical same-day rows (two ₹20 chai payments) are kept apart by the running balance if the CSV has one; otherwise by occurrence index within the file, with overlap windows between statements handled explicitly. **This is the riskiest design point and depends entirely on your real CSV.**
- Dry-run mode shows what would be inserted before committing.

### 4.2 Normalize
Parse dates and amounts to paise, split debit/credit columns or sign, clean descriptions, extract channel and counterparty from UPI narration strings. Anything unparseable is flagged and the import fails loudly rather than silently dropping rows.

### 4.3 Transaction typing (before categories)
This is the step that stops "every debit is an expense." Types: `expense`, `income`, `refund`, `own_transfer`, `cash_withdrawal`, `reversal`, `unknown`.
- Own-transfer: counterparty matches one of your accounts, or a debit/credit pair of equal amount within a short window across your accounts.
- Refund/reversal: credit matching a prior debit (same merchant, amount) within N days, or narration keywords.
- Cash withdrawal: ATM channel. Becomes spending only through manual cash entries, so the withdrawal itself is never double counted.
- Reports show non-expense types separately, as you required.

### 4.4 Categorize
Ordered, explainable rules: user override, then user rule, then system rule (merchant alias → category), then fallback to `Uncategorized` with `needs_review=true`. Each result stores the rule id and a plain-English reason.

---

## 5. Precedence and review (the correctness contract)

Effective value for a field on a transaction, highest wins:

1. User decision on that specific transaction
2. User-created rule ("always treat payee X as Groceries")
3. System rule, by priority
4. Fallback: `unknown` / `Uncategorized`, `needs_review = true`

Consequences:
- Rebuilding derived tables never loses a user correction, because corrections live in `decisions`, not in `transactions`.
- When you fix one transaction, the CLI/bot offers "apply to all from this payee?", which creates a user rule and re-evaluates only unreviewed rows.
- Every change is reversible by superseding, never deleting.
- This is covered by golden-file tests: fixed input CSV plus fixed decisions must always produce the same output.

---

## 6. Analytics and insights

- Implemented as SQL views for aggregates, Pandas for trends and outlier detection, so it works the same from CLI, API, and later the dashboard.
- Reports: received vs spent, monthly income vs expense, category spend, daily/weekly trends, top merchants/payees (by alias), allowance received vs spent vs remaining, month-over-month deltas, refunds/transfers/cash shown separately.
- "Insights" are rule-based and actionable, not charts: e.g. "Food delivery is 42% above your 3-month average; 6 orders after 10pm account for most of it." Unusual spend = robust z-score (median/MAD) per category plus an absolute floor so small amounts don't trigger alerts.
- Subscriptions and "potentially unnecessary" spend: recurring same-merchant, similar-amount detection, surfaced as suggestions you confirm.

---

## 7. Automation with n8n and Telegram

n8n only does: **trigger, call API, format, send.**

| Flow | Trigger | Calls |
|---|---|---|
| Statement processed | Watch folder, or you send the CSV to the bot | `POST /imports` then notify from `events` |
| Weekly summary | Cron Sun evening | `GET /reports/weekly` |
| Monthly report | Cron 1st | `GET /reports/monthly` |
| Budget alerts | Poll `GET /events?pending` | marks delivered |
| Bill reminders | Cron daily | `GET /recurring/due` |
| Cash entry | Telegram message `120 chai cash` | `POST /transactions/manual` |
| Review queue | Bot command `/review` | `GET /review`, `POST /decisions` |

Bank statements stay a manual download (no scraping, per your rules). The bot is the capture and review surface for everything the CSV can't see.

---

## 8. Security and privacy

- Never collect PINs, OTPs, passwords. Statements only.
- `data/` (raw files, SQLite DB, exports) lives **outside** the repo or is gitignored, plus a pre-commit hook that blocks `*.csv`, `*.db`, `.env`.
- Logs use internal ids only. A central redaction function strips account numbers, UPI IDs, phone numbers, reference IDs; tested with regexes against synthetic PII.
- Reports and Telegram messages use merchant names or your own aliases, never raw identifiers.
- API binds to localhost; bearer token from environment; Telegram handler restricted to an allowlisted chat id. n8n and the API run in the same Docker Compose network when containerized.
- Optional later: SQLCipher or disk encryption for the DB; encrypted backups.
- All tests use synthetic data. No real statement ever enters the repo.

---

## 9. Proposed repo layout

```
finance-os/
  docs/            ARCHITECTURE.md, ADRs, ROADMAP.md
  src/finance_core/
    domain/        types, money, enums
    ingest/        parsers/, dedup, importer
    classify/      typing, categorize, precedence, rules loader
    analytics/     reports, insights, budgets
    storage/       models, repositories, migrations/
    privacy/       redaction, hmac keys
  src/finance_api/ FastAPI routers, auth
  src/finance_cli/ Typer commands
  (seed rules live in src/finance_core/classify/rules/*.toml)
  tests/           unit, golden, synthetic fixtures
  workflows/       exported n8n JSON (no secrets)
  dashboard/       later
  data/            gitignored
```

---

## 10. Roadmap

| M | Goal | Done when |
|---|---|---|
| **M0** | Inspect your real CSV (redacted), write the first `BankParser`, repo skeleton, CI, privacy hooks | Parser round-trips a sample; tests green |
| **M1** | Immutable ingest + dedup + import batches | Re-importing the same or an overlapping file creates no duplicates |
| **M2** | Normalize + transaction typing | Transfers, refunds, cash withdrawals correctly separated on your data |
| **M3** | Categorization rules + decisions + CLI review | You can correct anything; corrections survive a full rebuild |
| **M4** | Analytics: monthly/category/merchant reports | Reports reconcile to statement totals |
| **M5** | Income sources, budgets, allowance plan, events | Threshold events fire correctly |
| **M6** | FastAPI + n8n + Telegram (alerts, summaries, cash entry) | Weekly summary arrives; `120 chai cash` is recorded |
| **M7** | Recurring/subscription detection, unusual-spend insights | Suggestions reviewable and reversible |
| **M8+** | Dashboard, multi-account polish, moving-out planner, savings goals | Driven by actual use |

Dependencies are strictly linear through M4. M5 and M6 can overlap. Nothing in M7+ needs schema redesign because the model above already accounts for it (multi-account, manual source, income kinds, recurring).

---

## 11. Key decisions (to be recorded as ADRs)

1. Modular monolith over services.
2. SQLite first, Postgres-compatible via SQLAlchemy/Alembic.
3. Integer paise for all money.
4. Immutable raw plus append-only decisions; derived tables rebuildable.
5. Rules before ML; ML only for suggestions behind the same decision/precedence layer.
6. n8n is orchestration only; no business logic in workflows.
7. HMAC-pseudonymized counterparty keys for grouping without exposing identifiers.
8. Typing (income/expense/transfer/refund/cash) is a separate stage before categorization.

---

## 12. Open questions (blocking M0)

1. Which bank, and one account or several?
2. A **redacted sample** of the CSV: header row plus ~10 rows with names, UPI IDs, account numbers, and reference IDs replaced. I need the columns, date/amount formats, whether there is a running balance column, and how UPI narrations look.
3. Does the statement cover overlapping date ranges between downloads (affects dedup)?
4. Where will this run initially: your laptop only, or an always-on machine/VPS (affects n8n scheduling and Telegram)?
5. Telegram bot token: do you already have one, or should we plan the setup?