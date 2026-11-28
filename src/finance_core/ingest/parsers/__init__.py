"""Registered bank parsers. Adding a bank means adding one file and one entry here."""

from __future__ import annotations

from pathlib import Path

from finance_core.ingest.parsers.au_sfb import AuSfbCsvParser
from finance_core.ingest.parsers.base import BankParser, ParseError

PARSERS: tuple[BankParser, ...] = (AuSfbCsvParser(),)


def detect_parser(path: Path) -> BankParser:
    for parser in PARSERS:
        if parser.detect(path):
            return parser
    raise ParseError("no registered parser recognises this file")
