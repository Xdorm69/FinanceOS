"""Closed vocabularies used across the system.

StrEnum members behave as plain strings (they compare equal to "debit" and are
stored as text), but a typo like Direction.DEBTI fails immediately instead of
silently creating a new category.
"""

from __future__ import annotations

from enum import StrEnum


class Direction(StrEnum):
    DEBIT = "debit"  # money left the account
    CREDIT = "credit"  # money arrived


class Channel(StrEnum):
    UPI = "upi"
    ATM = "atm"
    BANK_TRANSFER = "bank_transfer"  # NEFT / IMPS / RTGS / ACH
    CARD = "card"
    OTHER = "other"


class TxnType(StrEnum):
    """What a transaction *is*, decided before any spending category.

    Only EXPENSE counts as spending and only INCOME counts as earnings. Every
    other type is reported separately so that, for example, moving money between
    your own accounts or withdrawing cash never inflates your spending.
    """

    EXPENSE = "expense"
    INCOME = "income"
    REFUND = "refund"
    OWN_TRANSFER = "own_transfer"
    CASH_WITHDRAWAL = "cash_withdrawal"
    REVERSAL = "reversal"
    UNKNOWN = "unknown"
