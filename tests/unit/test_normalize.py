from datetime import date

import pytest

from finance_core.classify.normalize import detect_channel, extract_payee, normalize
from finance_core.domain.types import Channel, Direction
from finance_core.ingest.models import RawRow

SECRET = b"k" * 32


def _row(narration: str, *, debit: int = 0, credit: int = 0) -> RawRow:
    if not debit and not credit:
        credit = 10000
    return RawRow(
        row_number=1,
        txn_date=date(2026, 8, 1),
        value_date=date(2026, 8, 1),
        narration=narration,
        reference="REF1",
        debit_paise=debit,
        credit_paise=credit,
        balance_paise=50000,
    )


@pytest.mark.parametrize(
    ("narration", "channel"),
    [
        ("UPI/DR/1/NAME/ICIC/2/UPI", Channel.UPI),
        ("upi/cr/1/NAME/ICIC/2/UPI", Channel.UPI),
        ("ATW-1234-SOMEWHERE", Channel.ATM),
        ("NEFT-ABC123", Channel.BANK_TRANSFER),
        ("POS 1234 SHOP", Channel.CARD),
        ("SOMETHING UNRECOGNISED", Channel.OTHER),
        ("", Channel.OTHER),
    ],
)
def test_detect_channel(narration: str, channel: Channel) -> None:
    assert detect_channel(narration) is channel


def test_extracts_upi_payee_name_and_bank() -> None:
    narration = "UPI/CR/62130/TEST PAYER ONE/ICIC/000000001/UPI"
    assert extract_payee(narration, Channel.UPI) == ("TEST PAYER ONE", "ICIC")


@pytest.mark.parametrize("narration", ["UPI/CR/1", "UPI/CR/1//ICIC/2/UPI", ""])
def test_malformed_upi_gives_no_payee(narration: str) -> None:
    assert extract_payee(narration, Channel.UPI) is None


def test_non_upi_has_no_payee() -> None:
    assert extract_payee("NEFT/CR/1/NAME/BANK/2", Channel.BANK_TRANSFER) is None


def test_normalize_debit() -> None:
    n = normalize(_row("UPI/DR/1/TEST SHOP/HDFC/2/UPI", debit=15050), SECRET)
    assert (n.direction, n.amount_paise, n.balance_after_paise) == (Direction.DEBIT, 15050, 50000)
    assert n.channel is Channel.UPI and n.counterparty_key is not None


def test_normalize_credit_without_payee() -> None:
    n = normalize(_row("MISC ENTRY", credit=500000), SECRET)
    assert (n.direction, n.amount_paise, n.counterparty_key) == (Direction.CREDIT, 500000, None)


def test_same_payee_same_key_regardless_of_case_and_spacing() -> None:
    a = normalize(_row("UPI/DR/1/TEST  SHOP/HDFC/2/UPI", debit=100), SECRET)
    b = normalize(_row("UPI/DR/9/test shop/hdfc/8/UPI", debit=200), SECRET)
    assert a.counterparty_key == b.counterparty_key


def test_different_payees_and_secrets_give_different_keys() -> None:
    base = normalize(_row("UPI/DR/1/TEST SHOP/HDFC/2/UPI", debit=100), SECRET)
    other_name = normalize(_row("UPI/DR/1/TEST CAFE/HDFC/2/UPI", debit=100), SECRET)
    other_secret = normalize(_row("UPI/DR/1/TEST SHOP/HDFC/2/UPI", debit=100), b"z" * 32)
    assert base.counterparty_key != other_name.counterparty_key
    assert base.counterparty_key != other_secret.counterparty_key


def test_key_does_not_contain_the_name() -> None:
    n = normalize(_row("UPI/DR/1/TEST SHOP/HDFC/2/UPI", debit=100), SECRET)
    assert n.counterparty_key is not None
    assert "SHOP" not in n.counterparty_key.upper()


def test_repr_hides_personal_fields() -> None:
    n = normalize(_row("UPI/DR/1/TEST SHOP/HDFC/2/UPI", debit=100), SECRET)
    assert "TEST SHOP" not in repr(n)
