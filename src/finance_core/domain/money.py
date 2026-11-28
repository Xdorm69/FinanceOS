"""Money helpers. All amounts in this project are integer paise (1 rupee = 100 paise).

Why integers? Binary floats cannot represent most decimal fractions exactly
(0.1 + 0.2 != 0.3), so sums of many small payments drift. Integers are exact,
sum correctly, and compare reliably. We convert to/from text only at the edges:
parsing a statement (in) and displaying a report (out).
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

PAISE_PER_RUPEE = 100


class MoneyParseError(ValueError):
    """Raised when text cannot be read as an exact rupee amount."""


def parse_rupees_to_paise(text: str) -> int:
    """Parse a rupee string such as '1,234.50' or '₹ 20' into integer paise.

    Strict on purpose: more than two decimal places is an error rather than a
    silent rounding, because a statement that does this means we misread the
    column. Negative amounts are allowed here; direction handling is the
    parser's job, not this function's.
    """
    cleaned = text.strip().replace("₹", "").replace(",", "").replace(" ", "")
    if not cleaned:
        raise MoneyParseError("empty amount")
    try:
        # Decimal parses the text exactly; we never pass through float.
        rupees = Decimal(cleaned)
    except InvalidOperation as exc:
        raise MoneyParseError("not a number") from exc
    if not rupees.is_finite():
        raise MoneyParseError("not a finite number")
    paise = rupees * PAISE_PER_RUPEE
    if paise != paise.to_integral_value():
        raise MoneyParseError("more than two decimal places")
    return int(paise)


def _indian_group(digits: str) -> str:
    """Group digits the Indian way: last three, then pairs (12,34,567)."""
    if len(digits) <= 3:
        return digits
    head, tail = digits[:-3], digits[-3:]
    pairs: list[str] = []
    while len(head) > 2:
        pairs.insert(0, head[-2:])
        head = head[:-2]
    if head:
        pairs.insert(0, head)
    return ",".join([*pairs, tail])


def format_paise(paise: int) -> str:
    """Format integer paise for display, e.g. 12345678 -> '₹1,23,456.78'."""
    sign = "-" if paise < 0 else ""
    rupees, rem = divmod(abs(paise), PAISE_PER_RUPEE)
    return f"{sign}₹{_indian_group(str(rupees))}.{rem:02d}"
