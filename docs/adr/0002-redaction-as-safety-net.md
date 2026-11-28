# ADR 0002: Redaction is a safety net behind "don't carry identifiers"

Status: accepted (2026-11-28)

## Context
Bank narrations contain UPI IDs, phone numbers and reference numbers. Logs and error messages are the most common accidental leak path.

## Decision
- Primary defence: internal ids and HMAC counterparty keys are passed around; raw identifiers are kept out of logs by design.
- Safety net: `privacy/redaction.py` masks emails, UPI IDs, Indian phone numbers and 9-18 digit numbers. `configure_logging()` attaches a filter to every handler so all log output passes through it.
- Pattern order matters (email before UPI ID) and is covered by tests.

## Consequences
- Redaction is regex-based and can over-mask (a very large raw number may become `[NUMBER]`), which is the safe failure direction. Amounts must be logged via `format_paise`.
- Personal *names* cannot be reliably detected by regex. They are handled by never logging raw narrations and by showing user-assigned aliases instead.
