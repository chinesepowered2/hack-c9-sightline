"""Tests for round economy classification boundaries."""

from __future__ import annotations

import pytest

from sightline.economy import (
    ECO_LOADOUT_THRESHOLD,
    HALF_LOADOUT_THRESHOLD,
    classify_round_type,
)


@pytest.mark.parametrize(
    ("round_number", "loadout_value", "expected"),
    [
        (1, 0, "pistol"),
        (1, 50_000, "pistol"),
        (13, 0, "pistol"),
        (13, 30_000, "pistol"),
        (2, 0, "eco"),
        (2, ECO_LOADOUT_THRESHOLD - 1, "eco"),
        (2, ECO_LOADOUT_THRESHOLD, "half"),
        (2, HALF_LOADOUT_THRESHOLD - 1, "half"),
        (2, HALF_LOADOUT_THRESHOLD, "full"),
        (14, HALF_LOADOUT_THRESHOLD + 5_000, "full"),
    ],
)
def test_classify_round_type_boundaries(
    round_number: int,
    loadout_value: int,
    expected: str,
) -> None:
    assert classify_round_type(round_number, loadout_value) == expected
