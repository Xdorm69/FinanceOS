"""Pre-commit guard: refuse to commit files that look like personal financial data.

This is a second line of defence behind .gitignore. .gitignore only stops *new*
files from being staged by accident; this hook also catches `git add -f` and
files that were already tracked.

Rules:
  * Databases, spreadsheets and env files are never allowed.
  * CSV files are allowed only under tests/fixtures/ (synthetic data only).
"""

from __future__ import annotations

import sys
from pathlib import PurePosixPath

ALWAYS_BLOCKED_SUFFIXES = {".db", ".sqlite", ".sqlite3", ".xls", ".xlsx"}
ALWAYS_BLOCKED_NAMES = {".env"}
CSV_ALLOWED_PREFIX = ("tests", "fixtures")


def violation(path: str) -> str | None:
    """Return a human-readable reason if `path` must not be committed, else None."""
    p = PurePosixPath(path)
    if p.name in ALWAYS_BLOCKED_NAMES or (p.name.startswith(".env.") and p.name != ".env.example"):
        return "environment/secrets file"
    if p.suffix.lower() in ALWAYS_BLOCKED_SUFFIXES:
        return f"{p.suffix} files may contain personal data"
    if p.suffix.lower() == ".csv" and p.parts[:2] != CSV_ALLOWED_PREFIX:
        return "CSV outside tests/fixtures/ (only synthetic fixtures are allowed)"
    return None


def main(argv: list[str]) -> int:
    bad = [(path, reason) for path in argv if (reason := violation(path))]
    for path, reason in bad:
        print(f"BLOCKED: {path} -> {reason}", file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
