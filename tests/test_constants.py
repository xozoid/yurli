from __future__ import annotations

from pathlib import Path

from yurli.constants import (
    DEFAULT_ALPHABET,
    EXAMPLE_BLOCKLIST,
    ROUND_COUNT,
    SUPPORTED_BITS,
)


def test_identifier_defaults() -> None:
    assert DEFAULT_ALPHABET == (
        "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    )
    assert SUPPORTED_BITS == (16, 32, 64)
    assert ROUND_COUNT == 4


def test_example_blocklist_contains_packaged_entries() -> None:
    blocklist_file = Path(__file__).resolve().parents[1] / "yurli" / "blocklist.txt"

    assert EXAMPLE_BLOCKLIST
    entries = set(blocklist_file.read_text(encoding="utf-8").splitlines())
    assert entries == EXAMPLE_BLOCKLIST
