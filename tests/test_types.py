from __future__ import annotations

from typing import get_args

from yurli import IntegerWidth, RoundKeys


def test_integer_width_accepts_supported_values() -> None:
    assert get_args(IntegerWidth.__value__) == (16, 32, 64)


def test_round_keys_describes_four_integers() -> None:
    assert get_args(RoundKeys.__value__) == (int, int, int, int)
