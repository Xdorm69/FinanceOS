# ADR 0005: System decisions are derived; only user decisions are stored

Status: accepted (2026-11-28). Revises the "decision layer" in ARCHITECTURE.md section 3.

## Context
The original plan stored every classification, including those made by system rules, as append-only `decisions` rows. Rebuilding would then either duplicate those rows each time or need de-duplication logic, for no benefit: a system decision is fully determined by the raw data plus the current rules, so storing it adds nothing that recomputing cannot reproduce.

## Decision
- **System decisions are derived.** `transactions` is rebuilt wholesale by `finance rebuild`. Each row records the rule id, confidence and reason that produced its type, so every automatic decision stays explainable and reviewable.
- **Only user decisions are persisted** (M3), in an append-only `decisions` table that points at `raw_id`. `raw_id` is immutable, so these decisions survive any number of rebuilds. Precedence is unchanged: user decision > user rule > system rule > fallback.
- **User-owned labels live in their own table.** `counterparties(key, display_name, is_self)` is user data. A rebuild adds newly seen payees but never alters existing ones, which is why marking an account as "mine" persists.
- **Typing rules are TOML data** in the package (`classify/rules/typing.toml`), read with the stdlib `tomllib`. Chosen over YAML to avoid adding a dependency; the format is just as readable for this purpose. Rules are validated strictly: unknown condition names, malformed regexes, bad confidences and duplicate ids are errors, so a typo cannot create a rule that silently matches everything.
- **Review threshold is 0.7.** Rules below it put a transaction in the review queue.
- **Defaults are explicit about being guesses.** A debit with no specific rule is `expense` at exactly the threshold; a credit is `unknown` and always needs review, because a credit may be allowance, a refund or money from yourself. Nothing is typed `income` automatically until income sources exist (M5).
- **Payees are pseudonymised** with an HMAC key kept in `data/counterparty.key` (owner-only). Names are stored only in the local database and shown only by `finance counterparty list`.
- The whole rebuild is one database transaction.

## Consequences
- Editing rules and rebuilding is always safe and instant.
- The ATM, card, bank-transfer prefixes and the refund/reversal keywords are **assumptions** until checked against the real statement's narration shapes; the keyword rules are deliberately low-confidence for that reason.
- Losing `counterparty.key` changes every payee key and orphans your labels. Back it up with the database.
- Detecting own-account transfers by matching equal opposite amounts across two accounts is deferred until a second account exists.
