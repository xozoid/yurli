from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.conftest import pytest_make_parametrize_id

if TYPE_CHECKING:
    from collections.abc import Set as AbstractSet


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param({"b", "a"}, "set({'a', 'b'})", id="set"),
        pytest.param(frozenset({"b", "a"}), "frozenset({'a', 'b'})", id="frozenset"),
        pytest.param({1, "a"}, "set({'a', 1})", id="mixed-types"),
        pytest.param(set(), "set({})", id="empty"),
    ],
)
def test_parametrize_id_sorts_set_elements(
    pytestconfig: pytest.Config,
    value: AbstractSet[object],
    expected: str,
) -> None:
    result = pytest_make_parametrize_id(pytestconfig, value, "value")

    assert result == expected
