"""The contract every bank adapter implements."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from finance_core.ingest.models import ParsedStatement


class ParseError(ValueError):
    """The file is not in the shape the parser expects.

    Messages contain line numbers and column descriptions only, never cell
    contents, because cells hold personal data.
    """


class BankParser(Protocol):
    name: str
    version: str

    def detect(self, path: Path) -> bool:
        """Cheaply decide whether this parser understands the file."""
        ...

    def parse(self, path: Path) -> ParsedStatement:
        """Parse the whole file or raise ParseError. Never skip rows silently."""
        ...
