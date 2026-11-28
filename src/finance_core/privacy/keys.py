"""Pseudonymous payee keys.

We want "all payments to the same person" to group together without carrying
that person's name or UPI details through reports and logs. A keyed hash (HMAC)
does that: the same input and secret always give the same key, but the key cannot
be turned back into the name, and without the secret nobody can recompute keys
to test guesses (a plain hash could be brute-forced against a list of names).

The secret lives in the data directory, outside Git. If it is lost or replaced,
all keys change and any labels you attached to payees no longer match, so back it
up together with the database.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from pathlib import Path


def load_or_create_key(path: Path) -> bytes:
    """Return the secret, creating it (owner-read/write only) on first use."""
    if path.exists():
        return bytes.fromhex(path.read_text().strip())
    path.parent.mkdir(parents=True, exist_ok=True)
    key = secrets.token_bytes(32)
    # O_EXCL makes creation atomic: if two processes race, only one wins.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as handle:
        handle.write(key.hex())
    return key


def counterparty_key(secret: bytes, name: str, bank_code: str) -> str:
    """Stable key for a payee. Case and spacing differences do not matter."""
    normalized = f"{' '.join(name.upper().split())}|{bank_code.upper().strip()}"
    return hmac.new(secret, normalized.encode("utf-8"), hashlib.sha256).hexdigest()[:32]
