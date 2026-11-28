from pathlib import Path

import pytest
from pydantic import ValidationError

from finance_core.classify.rules import (
    REVIEW_THRESHOLD,
    TxnFacts,
    classify_type,
    load_rules,
)
from finance_core.domain.types import Channel, Direction, TxnType


def _facts(
    channel: Channel = Channel.UPI,
    direction: Direction = Direction.DEBIT,
    description: str = "UPI/DR/1/NAME/BANK/2/UPI",
    is_self: bool = False,
) -> TxnFacts:
    return TxnFacts(channel, direction, description, is_self)


def test_seed_rules_load_and_are_priority_ordered() -> None:
    rules = load_rules()
    assert len({r.id for r in rules}) == len(rules)
    priorities = [r.priority for r in rules]
    assert priorities == sorted(priorities, reverse=True)


@pytest.mark.parametrize(
    ("facts", "expected_type", "rule_id", "review"),
    [
        (_facts(), TxnType.EXPENSE, "default-debit", False),
        (_facts(direction=Direction.CREDIT), TxnType.UNKNOWN, "default-credit", True),
        (_facts(Channel.ATM, Direction.DEBIT, "ATW CASH"), TxnType.CASH_WITHDRAWAL,
         "atm-cash-withdrawal", False),
        (_facts(direction=Direction.CREDIT, description="REFUND FOR ORDER"), TxnType.REFUND,
         "refund-keyword", True),
        (_facts(direction=Direction.CREDIT, description="txn reversed to account"),
         TxnType.REVERSAL, "reversal-keyword", True),
        (_facts(is_self=True), TxnType.OWN_TRANSFER, "own-account-transfer", False),
        (_facts(direction=Direction.CREDIT, is_self=True), TxnType.OWN_TRANSFER,
         "own-account-transfer", False),
    ],
)  # fmt: skip
def test_seed_rule_decisions(
    facts: TxnFacts, expected_type: TxnType, rule_id: str, review: bool
) -> None:
    decision = classify_type(load_rules(), facts)
    assert (decision.txn_type, decision.rule_id, decision.needs_review) == (
        expected_type,
        rule_id,
        review,
    )
    assert decision.reason  # every decision explains itself


def test_refund_keyword_only_applies_to_credits() -> None:
    # A debit that merely mentions "refund" must not be typed as a refund.
    decision = classify_type(load_rules(), _facts(description="REFUND SHOP PAYMENT"))
    assert decision.txn_type is TxnType.EXPENSE


def test_a_credit_is_never_silently_income() -> None:
    decision = classify_type(load_rules(), _facts(direction=Direction.CREDIT))
    assert decision.txn_type is not TxnType.INCOME
    assert decision.confidence < REVIEW_THRESHOLD


def test_own_transfer_outranks_atm_rule() -> None:
    decision = classify_type(load_rules(), _facts(Channel.ATM, Direction.DEBIT, "ATW", True))
    assert decision.txn_type is TxnType.OWN_TRANSFER


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "rules.toml"
    path.write_text(body)
    return path


_RULE = """
[[rule]]
id = "{id}"
priority = {priority}
[rule.when]
direction = "debit"
[rule.then]
txn_type = "{type}"
confidence = 0.9
reason = "test"
"""


def test_ties_are_broken_by_file_order(tmp_path: Path) -> None:
    body = _RULE.format(id="first", priority=5, type="expense") + _RULE.format(
        id="second", priority=5, type="refund"
    )
    decision = classify_type(load_rules(_write(tmp_path, body)), _facts())
    assert decision.rule_id == "first"


def test_no_matching_rule_is_unknown_and_reviewed() -> None:
    decision = classify_type([], _facts())
    assert (decision.txn_type, decision.needs_review) == (TxnType.UNKNOWN, True)


def test_misspelt_condition_is_an_error_not_a_match_all(tmp_path: Path) -> None:
    body = _RULE.replace('direction = "debit"', 'directon = "debit"').format(
        id="x", priority=1, type="expense"
    )
    with pytest.raises(ValidationError):
        load_rules(_write(tmp_path, body))


def test_invalid_regex_is_rejected(tmp_path: Path) -> None:
    body = _RULE.replace('direction = "debit"', 'description_regex = "("').format(
        id="x", priority=1, type="expense"
    )
    with pytest.raises(ValidationError):
        load_rules(_write(tmp_path, body))


def test_unknown_type_and_bad_confidence_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        load_rules(_write(tmp_path, _RULE.format(id="x", priority=1, type="spending")))
    with pytest.raises(ValidationError):
        load_rules(
            _write(tmp_path, _RULE.format(id="x", priority=1, type="expense").replace("0.9", "1.5"))
        )


def test_duplicate_ids_are_rejected(tmp_path: Path) -> None:
    body = _RULE.format(id="same", priority=1, type="expense") * 2
    with pytest.raises(ValueError, match="unique"):
        load_rules(_write(tmp_path, body))
