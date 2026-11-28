"""Rule engine that decides a transaction's type.

Rules are DATA (a TOML file), not code, so they can be read, reviewed and changed
without touching Python, and every decision can name the rule that made it.

The engine is intentionally tiny: a rule matches when all of its conditions hold,
the highest-priority match wins, and the result carries a confidence and a
plain-English reason. There is no learning and nothing hidden.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator

from finance_core.domain.types import Channel, Direction, TxnType

REVIEW_THRESHOLD = 0.7  # below this, the transaction goes to the review queue
DEFAULT_RULES_PATH = Path(__file__).parent / "rules" / "typing.toml"


class RuleWhen(BaseModel):
    # extra="forbid" turns a misspelt condition into an error instead of a rule
    # that silently matches everything.
    model_config = ConfigDict(extra="forbid", frozen=True)

    channel: Channel | None = None
    direction: Direction | None = None
    description_regex: str | None = None
    counterparty_is_self: bool | None = None

    @field_validator("description_regex")
    @classmethod
    def _must_compile(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                re.compile(value)
            except re.error as exc:
                # re.error is not a ValueError, so convert it; otherwise pydantic would
                # let the raw exception escape instead of reporting a clean validation error.
                raise ValueError(f"invalid regular expression: {exc.msg}") from None
        return value


class RuleThen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    txn_type: TxnType
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str = Field(min_length=1)


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    priority: int
    when: RuleWhen
    then: RuleThen


@dataclass(frozen=True)
class TxnFacts:
    """Everything a rule is allowed to look at."""

    channel: Channel
    direction: Direction
    description: str
    counterparty_is_self: bool


@dataclass(frozen=True)
class TypeDecision:
    txn_type: TxnType
    rule_id: str
    confidence: float
    reason: str
    needs_review: bool


def load_rules(path: Path = DEFAULT_RULES_PATH) -> list[Rule]:
    with path.open("rb") as handle:
        data = tomllib.load(handle)
    rules = [Rule.model_validate(item) for item in data.get("rule", [])]
    ids = [r.id for r in rules]
    if len(ids) != len(set(ids)):
        raise ValueError("rule ids must be unique")
    # Highest priority first; sorted() is stable, so file order breaks ties.
    return sorted(rules, key=lambda r: -r.priority)


def _matches(rule: Rule, facts: TxnFacts) -> bool:
    """A rule matches only if every condition it states holds; unstated ones are ignored."""
    w = rule.when
    if w.channel is not None and w.channel != facts.channel:
        return False
    if w.direction is not None and w.direction != facts.direction:
        return False
    if w.counterparty_is_self is not None and w.counterparty_is_self != facts.counterparty_is_self:
        return False
    return not (
        w.description_regex is not None
        and re.search(w.description_regex, facts.description) is None
    )


def classify_type(rules: list[Rule], facts: TxnFacts) -> TypeDecision:
    """Return the decision of the first (highest-priority) matching rule."""
    for rule in rules:
        if _matches(rule, facts):
            t = rule.then
            return TypeDecision(
                txn_type=t.txn_type,
                rule_id=rule.id,
                confidence=t.confidence,
                reason=t.reason,
                needs_review=t.confidence < REVIEW_THRESHOLD,
            )
    # Reachable only if the rule file has no catch-all; still a safe answer.
    return TypeDecision(TxnType.UNKNOWN, "no-rule", 0.0, "no rule matched", True)
