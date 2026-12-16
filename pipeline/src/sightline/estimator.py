"""Utility landing spot estimator and confidence scoring.

Confidence formula:
    confidence = clamp(
        family_base * quality_factor * low_rate_factor * cap_factor,
        0.0,
        1.0,
    )

where:
    family_base:
        place = 0.80, arc = 0.60, wall = 0.70, self = 0.95, other = 0.0
    quality_factor:
        ok = 1.00, gap_exceeded = 0.60, missing_after = 0.65,
        missing_before = 0.75, missing_both = 0.0
    low_rate_factor:
        0.60 if low_rate else 1.00
    cap_factor:
        0.60 if (capped and not wall_piercing) else 1.00

Projectile heuristic:
    For "arc" abilities, horizontal launch velocity includes 0.5 * caster horizontal velocity
    as a heuristic approximation of momentum inheritance in VALORANT.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from sightline.ability_params import AbilityFamily, get_ability_param

FALLBACK_STAND_HEIGHT_CM = 160.0
WALL_OR_AIR_VIEW_Z_THRESHOLD = -0.05

FAMILY_BASE_CONFIDENCE: dict[AbilityFamily, float] = {
    "place": 0.80,
    "arc": 0.60,
    "wall": 0.70,
    "self": 0.95,
    "other": 0.0,
}

QUALITY_CONFIDENCE_FACTOR: dict[str, float] = {
    "ok": 1.0,
    "gap_exceeded": 0.6,
    "missing_after": 0.65,
    "missing_before": 0.75,
    "missing_both": 0.0,
}


@dataclass(frozen=True)
class Vec3:
    """3D vector in centimetres (position), unit direction (view), or cm/s (velocity)."""

    x: float
    y: float
    z: float


@dataclass(frozen=True)
class MapBounds:
    """2D map coordinate bounds from GRID game.map.bounds."""

    min_x: float
    min_y: float
    max_x: float
    max_y: float


@dataclass(frozen=True)
class LandingEstimate:
    """Estimated 2D landing coordinates, family, confidence, and range-cap flag."""

    est_x: float | None
    est_y: float | None
    family: AbilityFamily
    confidence: float
    capped: bool


def _clip_to_bounds(
    start_x: float,
    start_y: float,
    end_x: float,
    end_y: float,
    bounds: MapBounds,
) -> tuple[float, float]:
    if bounds.min_x <= end_x <= bounds.max_x and bounds.min_y <= end_y <= bounds.max_y:
        return end_x, end_y

    dx = end_x - start_x
    dy = end_y - start_y
    t_max = 1.0

    if dx > 1e-9 and end_x > bounds.max_x:
        t_max = min(t_max, (bounds.max_x - start_x) / dx)
    elif dx < -1e-9 and end_x < bounds.min_x:
        t_max = min(t_max, (bounds.min_x - start_x) / dx)

    if dy > 1e-9 and end_y > bounds.max_y:
        t_max = min(t_max, (bounds.max_y - start_y) / dy)
    elif dy < -1e-9 and end_y < bounds.min_y:
        t_max = min(t_max, (bounds.min_y - start_y) / dy)

    t_clamped = max(0.0, min(1.0, t_max))
    cx = start_x + dx * t_clamped
    cy = start_y + dy * t_clamped
    return (
        max(bounds.min_x, min(bounds.max_x, cx)),
        max(bounds.min_y, min(bounds.max_y, cy)),
    )


def estimate_landing(
    ability: str | None,
    position: Vec3 | None,
    view: Vec3 | None,
    velocity: Vec3 | None,
    quality: str,
    low_rate: bool,
    *,
    v0_override: float | None = None,
    map_bounds: MapBounds | None = None,
) -> LandingEstimate:
    """Estimate the 2D landing spot and confidence score for a single ability cast."""
    param = get_ability_param(ability)
    if param.family == "other":
        return LandingEstimate(
            est_x=None,
            est_y=None,
            family="other",
            confidence=0.0,
            capped=False,
        )

    if quality == "missing_both" or position is None or view is None:
        return LandingEstimate(
            est_x=None,
            est_y=None,
            family=param.family,
            confidence=0.0,
            capped=False,
        )

    h_len = math.hypot(view.x, view.y)
    hx = view.x / h_len if h_len > 1e-9 else 0.0
    hy = view.y / h_len if h_len > 1e-9 else 0.0

    est_x: float
    est_y: float
    capped = False

    if param.family == "self":
        est_x = position.x
        est_y = position.y
    elif param.family == "wall":
        half_wall = param.wall_length / 2.0 if param.wall_length > 0.0 else param.max_range / 2.0
        dist = min(param.max_range, half_wall)
        est_x = position.x + hx * dist
        est_y = position.y + hy * dist
    elif param.family == "place":
        if view.z >= WALL_OR_AIR_VIEW_Z_THRESHOLD:
            dist = param.max_range
            capped = True
        else:
            z0 = position.z if position.z > 0.0 else FALLBACK_STAND_HEIGHT_CM
            t_hit = -z0 / view.z
            horiz_dist = t_hit * h_len
            if horiz_dist > param.max_range:
                dist = param.max_range
                capped = True
            else:
                dist = horiz_dist
        est_x = position.x + hx * dist
        est_y = position.y + hy * dist
    else:
        v0 = v0_override if v0_override is not None else param.v0
        g = param.gravity if param.gravity > 0.0 else 1500.0
        z0 = position.z if position.z > 0.0 else FALLBACK_STAND_HEIGHT_CM
        vx = v0 * view.x + (0.5 * velocity.x if velocity is not None else 0.0)
        vy = v0 * view.y + (0.5 * velocity.y if velocity is not None else 0.0)
        vz = v0 * view.z
        disc = vz * vz + 2.0 * g * z0
        t_flight = (vz + math.sqrt(max(0.0, disc))) / g
        dx = vx * t_flight
        dy = vy * t_flight
        horiz_dist = math.hypot(dx, dy)
        if 0.0 < param.max_range < horiz_dist:
            scale = param.max_range / horiz_dist
            dx *= scale
            dy *= scale
            capped = True
        est_x = position.x + dx
        est_y = position.y + dy

    if map_bounds is not None:
        est_x, est_y = _clip_to_bounds(position.x, position.y, est_x, est_y, map_bounds)

    family_base = FAMILY_BASE_CONFIDENCE[param.family]
    quality_factor = QUALITY_CONFIDENCE_FACTOR.get(quality, 0.5)
    low_rate_factor = 0.6 if low_rate else 1.0
    cap_factor = 0.6 if (capped and not param.wall_piercing) else 1.0
    confidence = max(0.0, min(1.0, family_base * quality_factor * low_rate_factor * cap_factor))

    return LandingEstimate(
        est_x=est_x,
        est_y=est_y,
        family=param.family,
        confidence=confidence,
        capped=capped,
    )
