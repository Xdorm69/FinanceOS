import os
from pathlib import Path

import pytest

from finance_core.privacy.keys import counterparty_key, load_or_create_key


def test_creates_then_reuses_the_same_secret(tmp_path: Path) -> None:
    path = tmp_path / "sub" / "counterparty.key"
    first = load_or_create_key(path)
    assert len(first) == 32
    assert load_or_create_key(path) == first  # stable across runs


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions only")
def test_secret_file_is_owner_only(tmp_path: Path) -> None:
    path = tmp_path / "counterparty.key"
    load_or_create_key(path)
    assert path.stat().st_mode & 0o777 == 0o600


def test_two_installs_get_different_secrets(tmp_path: Path) -> None:
    assert load_or_create_key(tmp_path / "a.key") != load_or_create_key(tmp_path / "b.key")


def test_key_is_deterministic_and_fixed_length() -> None:
    secret = b"s" * 32
    key = counterparty_key(secret, "Some Name", "ICIC")
    assert key == counterparty_key(secret, "Some Name", "ICIC")
    assert len(key) == 32
