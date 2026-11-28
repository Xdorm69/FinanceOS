"""Where the application keeps its data.

Everything personal (the database and the raw statement copies) lives under one
directory, `data/` by default, which is gitignored. Set FINANCE_DATA_DIR to move
it, for example to an encrypted drive or a folder outside the repository.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path

    @classmethod
    def from_env(cls) -> Settings:
        return cls(data_dir=Path(os.environ.get("FINANCE_DATA_DIR", "data")))

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "finance.db"

    @property
    def db_url(self) -> str:
        # An absolute path makes the URL start with four slashes: sqlite:////abs/path
        return f"sqlite:///{self.db_path.resolve()}"

    def ensure_dirs(self) -> None:
        self.raw_dir.mkdir(parents=True, exist_ok=True)
