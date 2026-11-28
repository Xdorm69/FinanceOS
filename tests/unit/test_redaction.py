"""Redaction tests. Every identifier below is fabricated for testing."""

import logging

import pytest

from finance_core.privacy.redaction import RedactingFilter, redact


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("paid to rahul.sharma@okbank for lunch", "paid to [UPI_ID] for lunch"),
        ("UPI/DR/412345678901/shop@paytm", "UPI/DR/[NUMBER]/[UPI_ID]"),
        ("contact 9876543210 now", "contact [PHONE] now"),
        ("contact +91 98765 43210 now", "contact [PHONE] now"),
        ("contact +91-9876543210 now", "contact [PHONE] now"),
        ("A/c 123456789012345 debited", "A/c [NUMBER] debited"),
        ("mail me at jane.doe@example.com", "mail me at [EMAIL]"),
    ],
)
def test_redacts_identifiers(raw: str, expected: str) -> None:
    assert redact(raw) == expected


@pytest.mark.parametrize(
    "safe",
    [
        "Imported 42 rows",
        "Balance ₹1,23,456.78",
        "date 2026-11-28",
        "batch 17 duplicates 3",
    ],
)
def test_leaves_normal_text_alone(safe: str) -> None:
    assert redact(safe) == safe


def test_email_not_mistaken_for_upi() -> None:
    # The dot in the domain makes it an email; it must not become [UPI_ID].
    assert redact("x@mail.example.com") == "[EMAIL]"


def test_logging_filter_redacts_formatted_message(caplog: pytest.LogCaptureFixture) -> None:
    logger = logging.getLogger("redaction-test")
    handler = logging.StreamHandler()
    handler.addFilter(RedactingFilter())
    record = logger.makeRecord(
        "redaction-test", logging.INFO, __file__, 1, "paid %s", ("amit@okaxis",), None
    )
    assert handler.filter(record)
    assert record.getMessage() == "paid [UPI_ID]"
