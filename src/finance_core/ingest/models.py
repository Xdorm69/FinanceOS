"""Typed shapes produced by statement parsers.

A `RawRow` is "what the bank said", converted to safe types but not interpreted:
no categories, no merchant guessing, no income/expense decision. Interpretation
happens in later stages so the raw layer stays a faithful record.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StatementMeta(BaseModel):
    """Balances and period read from the statement's header block.

    Only the fields we use for verification are kept. Name, address, account
    number and nominee are deliberately NOT extracted: we never need them, and
    data we never read cannot leak.
    """

    model_config = ConfigDict(frozen=True)

    period_start: date | None = None
    period_end: date | None = None
    opening_balance_paise: int | None = None
    closing_balance_paise: int | None = None


class RawRow(BaseModel):
    """One transaction line, exactly as the bank reported it."""

    model_config = ConfigDict(frozen=True)

    row_number: int  # physical line in the file, so errors can point at it
    txn_date: date
    value_date: date
    # repr=False keeps these out of tracebacks, debug prints and log lines.
    narration: str = Field(repr=False)
    reference: str = Field(repr=False)
    debit_paise: int = Field(ge=0)
    credit_paise: int = Field(ge=0)
    balance_paise: int

    @model_validator(mode="after")
    def _exactly_one_side(self) -> RawRow:
        # A real transaction moves money one way. Both-zero or both-nonzero means
        # we misread the columns, so fail loudly rather than guess.
        if (self.debit_paise > 0) == (self.credit_paise > 0):
            raise ValueError("a row must have exactly one of debit or credit")
        return self


class ParsedStatement(BaseModel):
    model_config = ConfigDict(frozen=True)

    parser_name: str
    parser_version: str
    meta: StatementMeta
    rows: list[RawRow]
    # Non-empty records after the header that were not transactions (e.g. a
    # footer note). Reported, never silently dropped. Line numbers only.
    ignored_lines: list[int] = Field(default_factory=list)
