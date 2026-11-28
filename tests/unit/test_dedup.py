from datetime import date

from finance_core.ingest.dedup import dedup_keys
from finance_core.ingest.models import RawRow


def _row(n: int, *, debit: int = 0, credit: int = 2000, balance: int = 10000) -> RawRow:
    return RawRow(
        row_number=n,
        txn_date=date(2026, 8, 1),
        value_date=date(2026, 8, 1),
        narration="UPI/CR/1/TEST/ICIC/2/UPI",
        reference="REF1",
        debit_paise=debit,
        credit_paise=credit,
        balance_paise=balance,
    )


def test_keys_are_stable_and_ignore_row_position() -> None:
    a = dedup_keys(1, [_row(5)])
    b = dedup_keys(1, [_row(99)])  # same transaction at a different line in another file
    assert a == b


def test_account_is_part_of_the_key() -> None:
    assert dedup_keys(1, [_row(1)]) != dedup_keys(2, [_row(1)])


def test_different_balance_makes_different_key() -> None:
    # Two identical Rs 20 payments on one day differ by the balance after each.
    keys = dedup_keys(1, [_row(1, balance=10000), _row(2, balance=12000)])
    assert keys[0] != keys[1]


def test_rows_identical_in_every_field_still_get_distinct_keys() -> None:
    twins = [_row(1), _row(2), _row(3)]  # same everything, including balance
    keys = dedup_keys(1, twins)
    assert len(set(keys)) == 3
    assert dedup_keys(1, twins) == keys  # and the result is deterministic
