"""Turn a RawRow into a NormalizedTxn: clean fields plus channel and payee.

This is pure (no database, no I/O) so it is trivial to test. It does not decide
whether something is an expense or income; that is `rules.py`.

What is known and what is assumed:
  * KNOWN from a real sample: UPI narrations look like
        UPI/<CR|DR>/<ref>/<NAME>/<BANK>/<ref2>/UPI
    so the payee name is the 4th segment and the bank code the 5th.
  * ASSUMED, to be confirmed against the real file's narration shapes: the
    prefixes used for ATM, card and bank-transfer rows below. Unrecognised
    narrations become Channel.OTHER with no payee, which is the safe fallback.
"""

from __future__ import annotations

import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from finance_core.domain.types import Channel, Direction
from finance_core.ingest.models import RawRow
from finance_core.privacy.keys import counterparty_key

_PREFIX_TO_CHANNEL = {
    "UPI": Channel.UPI,
    "ATM": Channel.ATM,
    "ATW": Channel.ATM,
    "NEFT": Channel.BANK_TRANSFER,
    "IMPS": Channel.BANK_TRANSFER,
    "RTGS": Channel.BANK_TRANSFER,
    "ACH": Channel.BANK_TRANSFER,
    "NACH": Channel.BANK_TRANSFER,
    "POS": Channel.CARD,
    "ECOM": Channel.CARD,
}


class NormalizedTxn(BaseModel):
    model_config = ConfigDict(frozen=True)

    posted_at: date
    amount_paise: int  # always positive; `direction` says which way it moved
    direction: Direction
    balance_after_paise: int
    channel: Channel
    counterparty_key: str | None
    # Personal data: kept out of repr so it cannot leak through logs or tracebacks.
    description_clean: str = Field(repr=False)
    counterparty_name: str | None = Field(default=None, repr=False)


def detect_channel(narration: str) -> Channel:
    head = re.split(r"[/\- ]+", narration.strip().upper(), maxsplit=1)[0]
    return _PREFIX_TO_CHANNEL.get(head, Channel.OTHER)


def extract_payee(narration: str, channel: Channel) -> tuple[str, str] | None:
    """Return (name, bank_code) for UPI narrations, else None."""
    if channel is not Channel.UPI:
        return None
    parts = [p.strip() for p in narration.split("/")]
    if len(parts) < 5 or not parts[3]:
        return None
    return parts[3], parts[4]


def normalize(row: RawRow, secret: bytes) -> NormalizedTxn:
    channel = detect_channel(row.narration)
    payee = extract_payee(row.narration, channel)
    is_debit = row.debit_paise > 0
    return NormalizedTxn(
        posted_at=row.txn_date,
        amount_paise=row.debit_paise if is_debit else row.credit_paise,
        direction=Direction.DEBIT if is_debit else Direction.CREDIT,
        balance_after_paise=row.balance_paise,
        channel=channel,
        counterparty_key=counterparty_key(secret, *payee) if payee else None,
        description_clean=" ".join(row.narration.split()),
        counterparty_name=payee[0] if payee else None,
    )
