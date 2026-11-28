import pytest

from finance_core.domain.money import MoneyParseError, format_paise, parse_rupees_to_paise


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("0", 0),
        ("20", 2000),
        ("20.5", 2050),
        ("1,234.50", 123450),
        ("₹ 99.99", 9999),
        ("-45.10", -4510),
        ("  300.00 ", 30000),
    ],
)
def test_parse_valid(text: str, expected: int) -> None:
    assert parse_rupees_to_paise(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "abc", "12.345", "NaN", "Infinity", "1.2.3"])
def test_parse_rejects_bad_input(text: str) -> None:
    with pytest.raises(MoneyParseError):
        parse_rupees_to_paise(text)


def test_no_float_drift() -> None:
    # The classic float trap: 0.1 + 0.2 != 0.3. Integer paise must be exact.
    total = parse_rupees_to_paise("0.10") + parse_rupees_to_paise("0.20")
    assert total == parse_rupees_to_paise("0.30")


@pytest.mark.parametrize(
    ("paise", "expected"),
    [
        (0, "₹0.00"),
        (5, "₹0.05"),
        (99900, "₹999.00"),
        (123456, "₹1,234.56"),
        (12345678, "₹1,23,456.78"),
        (1234567890, "₹1,23,45,678.90"),
        (-4510, "-₹45.10"),
    ],
)
def test_format_uses_indian_grouping(paise: int, expected: str) -> None:
    assert format_paise(paise) == expected


def test_parse_then_format_round_trip() -> None:
    assert format_paise(parse_rupees_to_paise("1,23,456.78")) == "₹1,23,456.78"
