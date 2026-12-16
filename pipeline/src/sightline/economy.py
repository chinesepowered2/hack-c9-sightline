"""Round economy classification for VALORANT matches.

Thresholds per team total loadout value at round start:
- pistol: round 1 and round 13 (first round of each 12-round half)
- eco: loadout_value < 10000 credits
- half: 10000 <= loadout_value < 25000 credits
- full: loadout_value >= 25000 credits
"""

from __future__ import annotations

from typing import Literal

RoundType = Literal["pistol", "eco", "half", "full"]

PISTOL_ROUNDS: frozenset[int] = frozenset({1, 13})
ECO_LOADOUT_THRESHOLD: int = 10_000
HALF_LOADOUT_THRESHOLD: int = 25_000


def classify_round_type(round_number: int, team_loadout_value: int) -> RoundType:
    """Classify a round as pistol, eco, half, or full from round number and team loadout value."""
    if round_number in PISTOL_ROUNDS:
        return "pistol"
    if team_loadout_value < ECO_LOADOUT_THRESHOLD:
        return "eco"
    if team_loadout_value < HALF_LOADOUT_THRESHOLD:
        return "half"
    return "full"
