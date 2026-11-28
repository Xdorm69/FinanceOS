"""Strip personal identifiers from text before it reaches logs, reports or messages.

This is a safety net, not the primary defence. The primary defence is not
passing raw identifiers around at all (we use internal ids and HMAC keys).
Redaction exists so that a mistake, such as logging a raw bank narration while
debugging, cannot leak an account number or UPI ID.

The order of the patterns matters: more specific patterns run first so that,
for example, an email address is not half-eaten by the UPI pattern.
"""

from __future__ import annotations

import logging
import re

# (placeholder, pattern), applied top to bottom.
_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    # Email: handle@domain.tld  (a dot in the domain distinguishes it from a UPI ID)
    ("[EMAIL]", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    # UPI ID: handle@psp  (no dot after the @, e.g. name@okbank)
    ("[UPI_ID]", re.compile(r"[\w.\-]{2,64}@[A-Za-z][A-Za-z0-9]{1,30}")),
    # Indian mobile: optional +91 / 0, starts 6-9, ten digits, optional split 5+5
    (
        "[PHONE]",
        re.compile(r"(?<!\d)(?:\+91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"),
    ),
    # Account numbers (9-18 digits) and 12-digit UTR/reference numbers
    ("[NUMBER]", re.compile(r"(?<!\d)\d{9,18}(?!\d)")),
)


def redact(text: str) -> str:
    """Return `text` with emails, UPI IDs, phone numbers and long numbers masked."""
    for placeholder, pattern in _PATTERNS:
        text = pattern.sub(placeholder, text)
    return text


class RedactingFilter(logging.Filter):
    """Logging filter that redacts every record's message before it is emitted."""

    def filter(self, record: logging.LogRecord) -> bool:
        # Format first (so %-args are substituted), then redact the final text.
        record.msg = redact(record.getMessage())
        record.args = None
        return True


def configure_logging(level: int = logging.INFO) -> None:
    """Set up root logging so that *every* handler redacts personal data."""
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for handler in logging.getLogger().handlers:
        # Idempotent: calling this twice must not stack duplicate filters.
        if not any(isinstance(f, RedactingFilter) for f in handler.filters):
            handler.addFilter(RedactingFilter())
