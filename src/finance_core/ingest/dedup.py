"""Duplicate detection for overlapping statements.

Two statements often overlap (you download Aug-Oct, later Oct-Dec). The shared
rows must be stored once. A row's identity is everything the bank told us about
it: dates, narration, reference, amounts AND the running balance after it, plus
the account. The balance is what separates two genuine identical payments on the
same day: after paying Rs 20 twice the balance differs each time.

One edge remains: three rows identical in *every* field, including the balance
(e.g. +20, -20, +20 landing on the same balance with the same reference and
narration). We handle it with an "occurrence number": the first such row in a
file is occurrence 0, the second 1, and so on, so they get different keys.
(Bank reference numbers make this practically unreachable, but correctness
should not depend on that.)
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Sequence

from finance_core.ingest.models import RawRow


def dedup_keys(account_id: int, rows: Sequence[RawRow]) -> list[str]:
    """Return one stable SHA-256 key per row, in the same order as `rows`."""
    seen: Counter[tuple[str, ...]] = Counter()
    keys: list[str] = []
    for row in rows:
        identity = (
            row.txn_date.isoformat(),
            row.value_date.isoformat(),
            " ".join(row.narration.split()),  # collapse spacing differences
            row.reference,
            str(row.debit_paise),
            str(row.credit_paise),
            str(row.balance_paise),
        )
        occurrence = seen[identity]
        seen[identity] += 1
        payload = json.dumps([account_id, *identity, occurrence], separators=(",", ":"))
        keys.append(hashlib.sha256(payload.encode("utf-8")).hexdigest())
    return keys
