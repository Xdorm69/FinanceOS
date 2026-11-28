"""Rebuild the derived `transactions` table from the raw layer.

Because `transactions` is derived, rebuilding is always safe: raw rows are never
touched and your own data (accounts, counterparty labels such as "this is me")
lives in other tables that a rebuild does not modify. Run it after importing new
statements, after marking a payee as yourself, or after editing rules.

The whole rebuild is one database transaction: if anything fails, the previous
transactions table is still there, untouched.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from sqlalchemy import Engine, delete, select
from sqlalchemy.orm import Session

from finance_core.classify.normalize import normalize
from finance_core.classify.rules import Rule, TxnFacts, classify_type, load_rules
from finance_core.config import Settings
from finance_core.ingest.models import RawRow
from finance_core.privacy.keys import load_or_create_key
from finance_core.storage.models import Counterparty, RawTransaction, Transaction


@dataclass(frozen=True)
class RebuildResult:
    total: int
    by_type: dict[str, int]
    needs_review: int


def rebuild_transactions(
    engine: Engine, settings: Settings, rules: list[Rule] | None = None
) -> RebuildResult:
    rules = rules if rules is not None else load_rules()
    secret = load_or_create_key(settings.data_dir / "counterparty.key")

    with Session(engine) as session, session.begin():
        known = {c.key: c for c in session.scalars(select(Counterparty))}
        self_keys = {key for key, c in known.items() if c.is_self}

        session.execute(delete(Transaction))

        by_type: Counter[str] = Counter()
        review = 0
        total = 0
        for raw in session.scalars(select(RawTransaction).order_by(RawTransaction.id)):
            norm = normalize(RawRow.model_validate_json(raw.raw_json), secret)

            # A payee we have not seen yet is recorded (not marked as "self"), so it
            # appears in `finance counterparty list` for you to label.
            if norm.counterparty_key and norm.counterparty_key not in known:
                cp = Counterparty(
                    key=norm.counterparty_key,
                    display_name=norm.counterparty_name or "",
                    is_self=False,
                )
                session.add(cp)
                known[norm.counterparty_key] = cp
                session.flush()  # insert it before transactions that reference it

            decision = classify_type(
                rules,
                TxnFacts(
                    channel=norm.channel,
                    direction=norm.direction,
                    description=norm.description_clean,
                    counterparty_is_self=norm.counterparty_key in self_keys,
                ),
            )
            session.add(
                Transaction(
                    raw_id=raw.id,
                    account_id=raw.account_id,
                    posted_at=norm.posted_at,
                    amount_paise=norm.amount_paise,
                    direction=norm.direction.value,
                    balance_after_paise=norm.balance_after_paise,
                    description_clean=norm.description_clean,
                    channel=norm.channel.value,
                    counterparty_key=norm.counterparty_key,
                    txn_type=decision.txn_type.value,
                    type_rule_id=decision.rule_id,
                    type_confidence=decision.confidence,
                    type_reason=decision.reason,
                    needs_review=decision.needs_review,
                )
            )
            by_type[decision.txn_type.value] += 1
            review += decision.needs_review
            total += 1

    return RebuildResult(total=total, by_type=dict(by_type), needs_review=review)
