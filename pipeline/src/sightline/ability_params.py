"""Static parameter table for VALORANT ability landing estimation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

AbilityFamily = Literal["place", "arc", "wall", "self", "other"]

DEFAULT_ARC_V0 = 1600.0
DEFAULT_ARC_GRAVITY = 1500.0
DEFAULT_SOURCE = "estimate, refined by validation"


@dataclass(frozen=True)
class AbilityParam:
    """Physical and geometric parameters for one VALORANT ability.

    Units: max_range and wall_length in cm, v0 in cm/s, gravity in cm/s^2.
    All initial values are game-knowledge guesses marked in `source`.
    """

    ability_id: str
    family: AbilityFamily
    max_range: float = 0.0
    v0: float = 0.0
    gravity: float = DEFAULT_ARC_GRAVITY
    wall_length: float = 0.0
    air_or_wall: bool = False
    wall_piercing: bool = False
    source: str = DEFAULT_SOURCE


TRAP_LIKE_ABILITIES: tuple[str, ...] = (
    "trapwire",
    "alarmbot",
    "turret",
    "nanoswarm",
    "razorvine",
    "trademark",
    "sonic-sensor",
)


def _place(
    ability_id: str,
    max_range: float,
    *,
    air_or_wall: bool = False,
) -> AbilityParam:
    return AbilityParam(
        ability_id=ability_id,
        family="place",
        max_range=max_range,
        air_or_wall=air_or_wall,
    )


def _arc(
    ability_id: str,
    max_range: float,
    *,
    v0: float = DEFAULT_ARC_V0,
    gravity: float = DEFAULT_ARC_GRAVITY,
    wall_piercing: bool = False,
) -> AbilityParam:
    return AbilityParam(
        ability_id=ability_id,
        family="arc",
        max_range=max_range,
        v0=v0,
        gravity=gravity,
        wall_piercing=wall_piercing,
    )


def _wall(ability_id: str, max_range: float, wall_length: float | None = None) -> AbilityParam:
    return AbilityParam(
        ability_id=ability_id,
        family="wall",
        max_range=max_range,
        wall_length=max_range if wall_length is None else wall_length,
    )


def _self(ability_id: str) -> AbilityParam:
    return AbilityParam(ability_id=ability_id, family="self")


def _other(ability_id: str) -> AbilityParam:
    return AbilityParam(ability_id=ability_id, family="other", source="unmapped")


_PARAM_LIST: tuple[AbilityParam, ...] = (
    # Placeable utility (floor, wall, or air-placed within max range)
    _place("trapwire", 1500.0),
    _place("spycam", 2500.0, air_or_wall=True),
    _place("alarmbot", 500.0),
    _place("turret", 500.0),
    _place("trademark", 500.0),
    _place("sonic-sensor", 500.0),
    _place("barrier-mesh", 1200.0, air_or_wall=True),
    _place("stars", 5000.0, air_or_wall=True),
    _place("lockdown", 800.0),
    _place("cyber-cage", 1500.0, air_or_wall=True),
    _place("dark-cover", 5000.0, air_or_wall=True),
    _place("poison-cloud", 2500.0),
    _place("sky-smoke", 5000.0, air_or_wall=True),
    _place("cloudburst", 1200.0, air_or_wall=True),
    _place("owl-drone", 800.0),
    _place("prowler", 1000.0),
    _place("wingman", 2000.0),
    _place("dizzy", 1500.0, air_or_wall=True),
    _place("stealth-drone", 1500.0),
    _place("shear", 1500.0),
    _place("barrier-orb", 1000.0),
    _place("ruse", 5000.0, air_or_wall=True),
    _place("stim-beacon", 1000.0),
    _place("boom-bot", 1000.0),
    _place("trailblazer", 800.0),
    # Wall abilities (segment from caster along horizontal view)
    _wall("fast-lane", 5000.0),
    _wall("blaze", 2500.0),
    _wall("toxic-screen", 5000.0),
    _wall("high-tide", 5000.0),
    _wall("cascade", 3000.0),
    # Thrown / arced projectiles
    _arc("nanoswarm", 5000.0),
    _arc("razorvine", 4000.0),
    _arc("hot-hands", 5000.0),
    _arc("snake-bite", 5000.0),
    _arc("frag-ment", 5000.0),
    _arc("arc-rose", 4000.0),
    _arc("curveball", 4000.0),
    _arc("flash-drive", 4000.0),
    _arc("relay-bolt", 5000.0),
    _arc("gravity-well", 4000.0),
    _arc("nova-pulse", 4000.0),
    _arc("seize", 4000.0),
    _arc("paint-shells", 4000.0),
    _arc("mosh-pit", 4000.0),
    _arc("incendiary", 6000.0, v0=2000.0),
    _arc("slow-orb", 5000.0),
    _arc("gravnet", 4000.0),
    _arc("aftershock", 3000.0),
    _arc("meddle", 4000.0),
    _arc("cove", 4000.0),
    # Recon projectiles (faster launch speed)
    _arc("recon-bolt", 12000.0, v0=4000.0),
    _arc("shock-bolt", 12000.0, v0=4000.0),
    _arc("zero-point", 12000.0, v0=3000.0, wall_piercing=True),
    _arc("haunt", 6000.0, v0=2000.0),
    _arc("guided-salvo", 8000.0, v0=2000.0),
    # Self / movement abilities mapped to cast position
    _self("shrouded-step"),
    _self("from-the-shadows"),
    _self("high-gear"),
    _self("tailwind"),
    _self("dismiss"),
    _self("run-it-back"),
    _self("dimensional-drift"),
    _self("updraft"),
    _self("gatecrash"),
    _self("rendezvous"),
    _self("light-speed"),
    _self("refract"),
    # Explicitly unmapped
    _other("blade-storm"),
    _other("showstopper"),
)

ABILITY_PARAMS: dict[str, AbilityParam] = {param.ability_id: param for param in _PARAM_LIST}


def get_ability_param(ability_id: str | None) -> AbilityParam:
    """Look up ability parameters by ID, defaulting unknown IDs to family 'other'."""
    if not ability_id:
        return AbilityParam(ability_id="", family="other", source="unmapped")
    param = ABILITY_PARAMS.get(ability_id)
    if param is not None:
        return param
    return AbilityParam(ability_id=ability_id, family="other", source="unmapped")
